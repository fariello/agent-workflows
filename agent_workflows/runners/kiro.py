#!/usr/bin/env python3
"""Kiro CLI V3 queue and ad-hoc prompt driver (`agent_workflows/runners/kiro.py`).

Implements spec `72zaw-gop28` (R-01 through R-06) using:
- the qualified Kiro CLI V3 capability contract (`agent_workflows/host_capability_registry.py`),
- the host capability and OS sandbox boundary (`agent_workflows/host_sandbox_profile.py`),
- the host-neutral queue-driver binding (`agent_workflows/runner_shared.py::HostQueueBinding`,
  `run_queue_core`, `execute_item_core`, `run_adhoc_prompt_turn`), and
- the shared containment, redaction, and process-reaper boundaries
  (`lane_containment.py`, `host_runner.py`, `run_ledger_store.py`, `runner_shutdown.py`).
"""

from __future__ import annotations

import argparse
import contextlib
import copy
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
    extract_session_id,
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

#: Canonical Kiro host labels defined in `runner_shared.py` (`72zaw-gop28` R-07, `36gad-muc32` E-04).
KIRO_HOST_LABELS = runner_shared.KIRO_HOST_LABELS

DEFAULT_KIRO_EXECUTABLE = "kiro-cli"
DEFAULT_TIMEOUT = "480m"
DEFAULT_STALL_TIMEOUT = 1800.0
LANE_SCRATCH_SUBDIR = Path(".aw") / "state" / "lane-scratch"

KIRO_EXECUTOR_AGENT_NAME = "aw-kiro-executor"
KIRO_VERIFIER_AGENT_NAME = "aw-kiro-verifier"

# Least-privilege explicit tool allowlists (spec 72zaw-gop28 R-04).
# Verifier explicitly excludes mutating repository edit tools (`fs_write`).
KIRO_EXECUTOR_TOOLS: tuple[str, ...] = ("fs_read", "fs_write", "execute_bash")
KIRO_VERIFIER_TOOLS: tuple[str, ...] = ("fs_read", "execute_bash")

DEFAULT_RUNBOOK_TEXT = (
    "# Kiro IPD Driver Runbook\n\n"
    "Execute only the assigned approved Implementation Plan Document (IPD) inside the\n"
    "provided isolated git worktree. Follow every repository instruction, run real\n"
    "verification commands, commit only scoped changes through `aw commit`, write the\n"
    "required outcome JSON and report files, and never push or bypass lifecycle gates.\n"
)


# ---------------------------------------------------------------------------
# Basic helpers and shared wrappers bound to KIRO_HOST_LABELS
# ---------------------------------------------------------------------------


class StallWatchdog(runner_shared.StallWatchdog):
    """Kiro stall watchdog backed by runner_shared.StallWatchdog."""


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
    return runner_shared.driver_actor(state, labels=KIRO_HOST_LABELS)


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
        labels=KIRO_HOST_LABELS,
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
        labels=KIRO_HOST_LABELS,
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
        host_label=KIRO_HOST_LABELS.command,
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
        host_label=KIRO_HOST_LABELS.command,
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
        host_label=KIRO_HOST_LABELS.command,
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
        manifest, selectors, repo, types, labels=KIRO_HOST_LABELS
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
        labels=KIRO_HOST_LABELS,
        stale_ids=stale_ids,
        artifact_types=artifact_types,
    )


def write_report(run_dir: Path, state: dict[str, Any]) -> None:
    runner_shared.write_report(run_dir, state, labels=KIRO_HOST_LABELS)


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
        labels=KIRO_HOST_LABELS,
    )


def build_verifier_prompt(
    item: dict[str, Any],
    state: dict[str, Any],
    run_dir: Path,
    plan_path: Path,
) -> str:
    return runner_shared.build_verifier_prompt(
        item, state, run_dir, plan_path, labels=KIRO_HOST_LABELS
    )


def terminate_process(process: subprocess.Popen[Any]) -> None:
    runner_shutdown.terminate_process(process)


def _detect_driver_command() -> str:
    return runner_shared.detect_driver_command(labels=KIRO_HOST_LABELS)


def render_continuation_hint(
    state: dict[str, Any],
    run_dir: Path,
    driver_cmd: str | None = None,
) -> str:
    return runner_shared.render_continuation_hint(
        state, run_dir, driver_cmd, labels=KIRO_HOST_LABELS
    )


def print_status(run_dir: Path) -> None:
    runner_shared.print_status(run_dir, driver_label="kiro")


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
    return runner_shared._escalation_recorder(run_dir, item, labels=KIRO_HOST_LABELS)


def _add_output_mode_flags(
    sub_parser: argparse.ArgumentParser,
    verbosity_default: int | None = 0,
) -> None:
    runner_shared.add_output_mode_flags(
        sub_parser,
        verbosity_default=verbosity_default,
        verbose_help=(
            "Increase live stream detail: -v also shows reads and searches, -vv also shows raw "
            "tool parameters. Ignored under --raw/--quiet."
        ),
    )


def resolve_kiro(explicit_path: str | None) -> str:
    """Resolve the `kiro-cli` executable path, preserving explicit paths verbatim."""
    if explicit_path and str(explicit_path).strip():
        return str(explicit_path).strip()
    found = shutil.which(DEFAULT_KIRO_EXECUTABLE)
    return found or DEFAULT_KIRO_EXECUTABLE


# ---------------------------------------------------------------------------
# Fail-closed V3 qualification, KIRO_HOME, policy, and sandbox checks
# ---------------------------------------------------------------------------


def _kiro_version_runner(
    executable: str,
) -> Callable[[Sequence[str]], tuple[int, str, str]]:
    """Run `[executable, "--version"]` with `shell=False` and bounded timeout."""

    def _run(cmd: Sequence[str]) -> tuple[int, str, str]:
        actual = [executable, *list(cmd)[1:]] if cmd else [executable, "--version"]
        proc = subprocess.run(
            actual,
            shell=False,
            capture_output=True,
            text=True,
            check=False,
            timeout=5,
        )
        return proc.returncode, proc.stdout, proc.stderr

    return _run


def preflight_kiro_qualification(
    *,
    executable: str = DEFAULT_KIRO_EXECUTABLE,
    require_sandbox: bool = False,
    require_isolated_auth: bool = True,
    require_api_key: bool = True,
    registry: host_capability_registry.HostCapabilityRegistry | None = None,
    version_runner: Any = None,
    env: Mapping[str, str] | None = None,
    now: Any = None,
    item_id: str = "kiro-run",
) -> tuple[HostSandboxCapabilities, host_capability_registry.KiroQualificationVerdict]:
    """Fail-closed Kiro CLI V3 qualification and isolated-auth preflight (R-01, R-05).

    Calls `host_sandbox_profile.preflight_host_capabilities` and
    `host_capability_registry.is_kiro_v3_qualified` before creating a run or
    launching a subprocess. Raises `DriverError` when V3 qualification evidence
    is missing, expired, below V3 (including 2.21.0), lacks isolated `KIRO_HOME`
    auth proof, lacks `KIRO_API_KEY` in the process environment, or lacks
    `kiro_sandbox` evidence when `--sandbox` is requested.
    """
    source_env = env if env is not None else os.environ
    load_note: str | None = None
    if registry is None:
        reg, load_note = host_capability_registry.load_kiro_qualification_registry(
            env=source_env
        )
    else:
        reg = registry

    v_runner = (
        version_runner
        if version_runner is not None
        else _kiro_version_runner(executable)
    )
    caps = detect_host_capabilities(
        "kiro",
        kiro_registry=reg,
        kiro_version_runner=v_runner,
        now=now,
    )
    preflight = host_sandbox_profile.preflight_host_capabilities(
        host_sandbox_profile.ACTION_EXECUTE,
        caps,
        host="kiro",
        item=item_id,
    )
    if not preflight.ok:
        detail = caps.probe_notes.get(host_sandbox_profile.CAP_KIRO_V3_CONTRACT, "")
        extra = f" ({detail})" if detail else ""
        if load_note and load_note not in extra:
            extra = f"{extra} [{load_note}]"
        hint = (
            " Run 'aw host qualify kiro' to qualify kiro-cli V3 and save the registry."
            if "aw host qualify kiro" not in extra
            else ""
        )
        raise DriverError(f"{preflight.message}{extra}{hint}")

    verdict = host_capability_registry.is_kiro_v3_qualified(
        reg,
        caps.host_version,
        require_sandbox=require_sandbox,
        require_isolated_auth=require_isolated_auth,
        now=now,
    )
    if not verdict.qualified:
        reasons = "; ".join(verdict.reasons) or f"status={verdict.status}"
        if load_note and load_note not in reasons:
            reasons = f"{load_note}; {reasons}"
        if require_sandbox:
            raise DriverError(
                f"Kiro --sandbox was requested, but current V3 qualification evidence does not "
                f"establish {host_capability_registry.KIRO_CAP_SANDBOX}: {reasons}"
            )
        raise DriverError(
            f"Kiro CLI V3 qualification refused dispatch ({verdict.status}): {reasons}"
        )

    if require_isolated_auth and require_api_key:
        api_key = str(source_env.get("KIRO_API_KEY") or "").strip()
        if not api_key:
            cli_logged_in, login_detail = (
                host_capability_registry.detect_kiro_cli_login(
                    executable=executable,
                    env=source_env,
                )
            )
            if not cli_logged_in:
                raise DriverError(
                    "KIRO_API_KEY is required in the process environment (or an active "
                    "`kiro-cli login` session verified by `kiro-cli whoami`) for per-lane "
                    f"KIRO_HOME isolation (spec 72zaw-gop28 R-05, D-4; whoami: {login_detail}). "
                    "Refusing dispatch fail-closed."
                )

    return caps, verdict


def validate_kiro_resume_worktree(
    state: Mapping[str, Any],
    session_id: str,
    agent_dir: Path | str,
) -> None:
    """Refuse cross-worktree `--resume-id` reuse before subprocess launch (R-03).

    Kiro CLI V3 sessions are directory-scoped and locked to one active process.
    """
    sid = str(session_id).strip()
    if not sid:
        return
    target_dir = str(Path(agent_dir).expanduser().resolve())

    recorded = state.get("kiro_session_worktrees")
    if isinstance(recorded, Mapping):
        owner = recorded.get(sid)
        if owner is not None and str(owner).strip():
            owner_resolved = str(Path(str(owner)).expanduser().resolve())
            if owner_resolved != target_dir:
                raise DriverError(
                    f"Refusing cross-worktree Kiro --resume-id reuse: session {sid!r} "
                    f"belongs to worktree {owner_resolved!r}, not {target_dir!r} "
                    "(spec 72zaw-gop28 R-03)."
                )

    queue = state.get("queue")
    if isinstance(queue, Sequence):
        for entry in queue:
            if not isinstance(entry, Mapping):
                continue
            entry_owner_wt = entry.get("kiro_session_worktree") or entry.get(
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
                        f"Refusing cross-worktree Kiro --resume-id reuse: session {sid!r} "
                        f"is bound to lane {owner_resolved!r}, not {target_dir!r} "
                        "(spec 72zaw-gop28 R-03)."
                    )
            for att in entry.get("attempts") or ():
                if not isinstance(att, Mapping):
                    continue
                att_sid = att.get("session_id")
                if not isinstance(att_sid, str) or att_sid != sid:
                    continue
                if att.get("session_invalidated_by_switch"):
                    raise DriverError(
                        f"Refusing cross-host Kiro --resume-id reuse: session {sid!r} "
                        "was invalidated by a host or model switch (spec 72zaw-gop28 R-03)."
                    )
                owner_wt = att.get("worktree") or entry_owner_wt
                if owner_wt:
                    owner_resolved = str(Path(str(owner_wt)).expanduser().resolve())
                    if owner_resolved != target_dir:
                        raise DriverError(
                            f"Refusing cross-worktree Kiro --resume-id reuse: session {sid!r} "
                            f"is bound to lane {owner_resolved!r}, not {target_dir!r} "
                            "(spec 72zaw-gop28 R-03)."
                        )


def materialize_kiro_lane_policy(
    *,
    scratch_root: Path,
    kiro_home: Path,
    agent_dir: Path,
    is_verifier: bool,
    add_dirs: Sequence[str] = (),
    custom_agent_name: str | None = None,
) -> tuple[str, tuple[str, ...], Path]:
    """Write lane-local restrictive Kiro custom-agent config and return `(agent_name, trust_tools, path)`.

    Enforces spec `72zaw-gop28` R-04 and R-06:
    - Restrictive executor/verifier agent config stored inside lane-local scratch and lane `KIRO_HOME`.
    - Explicit least-privilege tool allowlist (`trustAllTools: false`, no `--trust-all-tools`).
    - Verifier config excludes mutating repository edit tools (`fs_write`).
    - Repeatable `--add-dir` directories are translated into explicit `allowedDirectories` /
      `allowedPaths` entries after fail-closed validation via `runner_shared.normalize_add_dirs`.
    - Never writes credentials (`KIRO_API_KEY`) or environment secrets into policy files.
    """
    normalized_add_dirs = runner_shared.normalize_add_dirs(add_dirs)
    resolved_workspace = str(agent_dir.expanduser().resolve())
    allowed_dirs = [resolved_workspace]
    for extra in normalized_add_dirs:
        if extra not in allowed_dirs:
            allowed_dirs.append(extra)

    if is_verifier:
        default_name = KIRO_VERIFIER_AGENT_NAME
        tools = KIRO_VERIFIER_TOOLS
        denied_tools: list[str] = ["fs_write"]
        role = "verifier"
        description = (
            "Read-only lane-scoped Kiro verifier policy generated by aw kiro run "
            "(mutating repository edits excluded)."
        )
        tools_settings: dict[str, Any] = {
            "fs_read": {"allowedPaths": list(allowed_dirs)},
        }
    else:
        default_name = KIRO_EXECUTOR_AGENT_NAME
        tools = KIRO_EXECUTOR_TOOLS
        denied_tools = []
        role = "executor"
        description = (
            "Least-privilege lane-scoped Kiro executor policy generated by aw kiro run."
        )
        tools_settings = {
            "fs_read": {"allowedPaths": list(allowed_dirs)},
            "fs_write": {"allowedPaths": list(allowed_dirs)},
        }

    effective_agent = (
        custom_agent_name.strip()
        if isinstance(custom_agent_name, str) and custom_agent_name.strip()
        else default_name
    )
    safe_file_stem = (
        re.sub(r"[^A-Za-z0-9._-]+", "_", effective_agent).strip("_") or default_name
    )

    allowed_match_globs: list[str] = []
    for d in allowed_dirs:
        allowed_match_globs.append(d)
        allowed_match_globs.append(f"{d}/**")

    if is_verifier:
        tools_settings["read"] = {"allowedPaths": list(allowed_match_globs)}
    else:
        tools_settings["read"] = {"allowedPaths": list(allowed_match_globs)}
        tools_settings["write"] = {"allowedPaths": list(allowed_match_globs)}

    v3_permission_rules: list[dict[str, Any]] = [
        {
            "capability": "fs_read",
            "match": list(allowed_match_globs),
            "effect": "allow",
        },
    ]
    if not is_verifier:
        v3_permission_rules.append(
            {
                "capability": "fs_write",
                "match": list(allowed_match_globs),
                "effect": "allow",
            }
        )
    v3_permission_rules.extend(
        [
            {"capability": "shell", "effect": "allow"},
            {"capability": "skill", "effect": "allow"},
        ]
    )

    policy_doc: dict[str, Any] = {
        "schemaVersion": 1,
        "name": effective_agent,
        "role": role,
        "description": description,
        "trustAllTools": False,
        "allowRepositoryMutations": not is_verifier,
        "tools": list(tools),
        "allowedTools": list(tools),
        "deniedTools": denied_tools,
        "workspaceRoot": resolved_workspace,
        "allowedDirectories": list(allowed_dirs),
        "subagents": {
            "inheritParentPermissions": True,
            "cannotReplaceLaneIsolation": True,
        },
        "toolsSettings": tools_settings,
        "permissions": {"rules": v3_permission_rules},
    }

    encoded = json.dumps(policy_doc, indent=2, sort_keys=True) + "\n"
    kiro_agents_dir = kiro_home / "agents"
    kiro_agents_dir.mkdir(parents=True, exist_ok=True)
    kiro_policy_path = kiro_agents_dir / f"{safe_file_stem}.json"
    kiro_policy_path.write_text(encoded, encoding="utf-8")

    scratch_agents_dir = scratch_root / "kiro-agents"
    scratch_agents_dir.mkdir(parents=True, exist_ok=True)
    scratch_policy_path = scratch_agents_dir / f"{safe_file_stem}.json"
    if scratch_policy_path.resolve() != kiro_policy_path.resolve():
        scratch_policy_path.write_text(encoded, encoding="utf-8")

    return effective_agent, tools, kiro_policy_path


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
        home / ".kiro",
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

    Mirrors `agent_workflows/runners/oc.py::_apply_execution_profile`: fails closed
    (`HardModeUnavailableError` / `SandboxProfileError`) whenever hardened OS
    containment is requested and cannot activate, is combined with `--add-dir`,
    lacks an isolated worktree, or targets a clean-delta repository.
    """
    options = state.get("options", {})
    requested = options.get("execution_profile")
    req_norm = (requested or "default").strip().lower()
    if req_norm in ("", "default"):
        select_execution_profile(requested, HostSandboxCapabilities())
        return argv

    try:
        capabilities = runner_shared.ensure_frozen_host_capabilities(
            state,
            "kiro",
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


def _kiro_posture_record(
    *,
    agent_name: str,
    trust_tools: Sequence[str],
    policy_path: Path,
    sandbox_enabled: bool,
    add_dirs: Sequence[str],
) -> lane_containment.HostPostureRecord:
    """Build the R4.1a host posture statement for Kiro V3 least-privilege lanes."""
    layers = [
        "R4.1 host denial: Kiro V3 headless mode with explicit least-privilege --trust-tools and lane-local agent policy (no --trust-all-tools)"
    ]
    if sandbox_enabled:
        layers.append("Kiro CLI V3 --sandbox containment active")
    layers.extend(lane_containment.CONTAINMENT_LAYERS_WITHOUT_HOST_DENIAL)
    return lane_containment.HostPostureRecord(
        host="kiro",
        posture=lane_containment.HOST_POSTURE_DENIED,
        reason=(
            f"the runner supplied lane-local custom-agent policy {agent_name!r} with explicit "
            f"--trust-tools={','.join(trust_tools)} and isolated per-lane KIRO_HOME"
        ),
        layers=tuple(layers),
        requested={
            "agent": agent_name,
            "trust_tools": list(trust_tools),
            "trust_all_tools": False,
            "sandbox": bool(sandbox_enabled),
            "add_dirs": list(add_dirs),
        },
        policy_source=str(policy_path),
    )


# ---------------------------------------------------------------------------
# JSON Lines rendering, checkpoint detection, and redaction helpers
# ---------------------------------------------------------------------------


def _kiro_tool_name(event: Mapping[str, Any]) -> str:
    update = host_capability_registry._acp_session_update(event)
    if update is not None:
        for key in ("title", "kind", "toolName", "tool", "name"):
            val = update.get(key)
            if isinstance(val, str) and val.strip():
                return val.strip()
    for key in ("tool", "toolName", "tool_name", "name"):
        val = event.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    part = event.get("part")
    if isinstance(part, Mapping):
        for key in ("tool", "toolName", "name"):
            val = part.get(key)
            if isinstance(val, str) and val.strip():
                return val.strip()
    return ""


def _kiro_tool_input(event: Mapping[str, Any]) -> Mapping[str, Any]:
    update = host_capability_registry._acp_session_update(event)
    if update is not None:
        raw_input = update.get("rawInput") or update.get("input")
        if isinstance(raw_input, Mapping):
            return raw_input
        locs = update.get("locations")
        if isinstance(locs, list) and locs and isinstance(locs[0], Mapping):
            p = locs[0].get("path")
            if isinstance(p, str) and p.strip():
                return {"path": p.strip()}
    for key in ("input", "arguments", "parameters", "params"):
        val = event.get(key)
        if isinstance(val, Mapping):
            return val
    part = event.get("part")
    if isinstance(part, Mapping):
        st = part.get("state")
        if isinstance(st, Mapping) and isinstance(st.get("input"), Mapping):
            return st["input"]
    return {}


def is_kiro_safe_checkpoint(line: str) -> bool:
    """Return True when a Kiro V3 JSONL line represents a safe stop checkpoint."""
    ev, err = host_capability_registry.parse_kiro_jsonl_line(line)
    if err is not None or ev is None:
        return False
    ev_type = str(ev.get("type") or ev.get("event") or "").strip().lower()
    if ev_type in (
        "result",
        "runfinished",
        "run_finished",
        "done",
        "complete",
        "completed",
        "turn_complete",
    ):
        return True
    update = host_capability_registry._acp_session_update(ev)
    if update is not None:
        su = str(update.get("sessionUpdate") or "").strip().lower()
        if su == "tool_call_update":
            u_status = str(update.get("status") or "").strip().lower()
            if u_status in ("completed", "done", "success", "failed"):
                return True
    if ev_type in ("tool_use", "tool_call", "tool_result", "tool"):
        status = str(ev.get("status") or "").strip().lower()
        if status in ("completed", "done", "success"):
            return True
        part = ev.get("part")
        if isinstance(part, Mapping):
            st = part.get("state")
            if isinstance(st, Mapping) and str(
                st.get("status") or ""
            ).strip().lower() in (
                "completed",
                "done",
                "success",
            ):
                return True
    return False


def render_kiro_event(
    raw_line: str,
    pal: Palette,
    *,
    verbosity: int = 0,
    repo_root: str | Path | None = None,
    work_dir: str | Path | None = None,
    tracker: StreamTracker | None = None,
) -> str | None:
    """Render one Kiro CLI V3 `stream-json` line for live operator output.

    Contract (shared with `host_sandbox_profile._probe_host_event_renderer`):
    - Returns a non-empty rendered string containing the tool name for canonical Kiro tool events.
    - Returns `None` for well-formed non-tool control events (such as `session`, `heartbeat`,
      `runStarted`, `sandboxStatus`, `config_option_update`, or unknown structured types) so the
      capability probe distinguishes a real parser from passthrough.
    - Returns a fallback string for unparseable non-empty plain-text lines.
    """
    del repo_root, work_dir
    stripped = raw_line.strip()
    if not stripped:
        return None

    ev, err = host_capability_registry.parse_kiro_jsonl_line(stripped)
    if err is not None or ev is None:
        return f"  {stripped}"

    ev_type = str(ev.get("type") or ev.get("event") or "").strip().lower()

    if host_capability_registry._is_kiro_run_error_event(ev):
        msg = host_capability_registry._extract_kiro_error_message(ev)
        return pal(f"  ! kiro error: {msg}", "red")

    acp_update = host_capability_registry._acp_session_update(ev)
    if acp_update is not None:
        su = str(acp_update.get("sessionUpdate") or "").strip().lower()
        if su in ("tool_call", "tool_call_update"):
            u_status = str(acp_update.get("status") or "").strip().lower()
            # Render initial tool_call and terminal tool_call_update; suppress noisy in_progress
            # duplicates unless verbosity >= 2.
            if (
                su == "tool_call_update"
                and u_status
                not in (
                    "completed",
                    "failed",
                    "denied",
                )
                and verbosity < 2
            ):
                return None
            tool_name = _kiro_tool_name(ev) or "tool"
            tool_input = _kiro_tool_input(ev)
            u_kind = str(acp_update.get("kind") or "").strip().lower()
            if tracker is not None and (
                u_kind in ("edit", "write")
                or tool_name.lower() in ("fs_write", "write", "edit", "write file")
            ):
                target_path = (
                    tool_input.get("path")
                    or tool_input.get("filePath")
                    or tool_input.get("file_path")
                )
                if isinstance(target_path, str) and target_path.strip():
                    tracker.note_modified_file(target_path.strip())
            detail = ""
            if "command" in tool_input and isinstance(tool_input["command"], str):
                detail = tool_input["command"].strip()
            elif "path" in tool_input and isinstance(tool_input["path"], str):
                detail = tool_input["path"].strip()
            elif verbosity >= 2 and tool_input:
                detail = json.dumps(tool_input, sort_keys=True)
            status_tag = (
                f" [{u_status}]"
                if u_status and (verbosity >= 1 or u_status in ("failed", "denied"))
                else ""
            )
            color = "red" if u_status in ("failed", "denied") else "cyan"
            if detail:
                return pal(f"  > {tool_name}{status_tag}: {detail}", color)
            return pal(f"  > {tool_name}{status_tag}", color)
        if su == "agent_message_chunk":
            text = host_capability_registry._extract_kiro_text_chunk(ev).strip()
            if text and verbosity >= 1:
                return f"  {text}"
            return None
        return None

    is_tool = ev_type in ("tool_use", "tool_call", "tool_result", "tool") or (
        "tool" in ev or "toolName" in ev
    )
    if is_tool:
        tool_name = _kiro_tool_name(ev) or "tool"
        tool_input = _kiro_tool_input(ev)
        status = str(ev.get("status") or "").strip().lower()
        if tracker is not None and tool_name in ("fs_write", "write", "edit"):
            target_path = (
                tool_input.get("path")
                or tool_input.get("filePath")
                or tool_input.get("file_path")
            )
            if isinstance(target_path, str) and target_path.strip():
                tracker.note_modified_file(target_path.strip())

        detail = ""
        if "command" in tool_input and isinstance(tool_input["command"], str):
            detail = tool_input["command"].strip()
        elif "path" in tool_input and isinstance(tool_input["path"], str):
            detail = tool_input["path"].strip()
        elif verbosity >= 2 and tool_input:
            detail = json.dumps(tool_input, sort_keys=True)

        status_tag = f" [{status}]" if status and verbosity >= 1 else ""
        if detail:
            return pal(f"  > {tool_name}{status_tag}: {detail}", "cyan")
        return pal(f"  > {tool_name}{status_tag}", "cyan")

    if ev_type in (
        "assistant",
        "assistant_message",
        "text",
        "message",
        "delta",
        "content",
    ):
        text = host_capability_registry._extract_kiro_text_chunk(ev).strip()
        if text:
            return f"  {text}"
        return None

    if ev_type in (
        "result",
        "runfinished",
        "run_finished",
        "done",
        "complete",
        "completed",
        "turn_complete",
    ):
        if tracker is not None:
            usage = ev.get("usage")
            if not isinstance(usage, Mapping) and isinstance(ev.get("data"), Mapping):
                usage = ev["data"].get("usage")
            if isinstance(usage, Mapping):
                try:
                    inp = int(
                        usage.get("input_tokens") or usage.get("inputTokens") or 0
                    )
                    out = int(
                        usage.get("output_tokens") or usage.get("outputTokens") or 0
                    )
                    cache = int(
                        usage.get("cache_tokens") or usage.get("cacheTokens") or 0
                    )
                    cost = float(ev.get("cost") or usage.get("cost") or 0.0)
                    tracker.update(inp=inp, out=out, cache=cache, cost=cost)
                except (TypeError, ValueError):
                    pass
        return None

    return None


def _redact_kiro_text(text: str, policy: RedactionPolicy) -> tuple[str, bool]:
    if not text:
        return "", False
    redacted, was_redacted = policy.redact({"text": text})
    return str(redacted.get("text", text)), bool(was_redacted)


def _redact_kiro_jsonl_line(raw_line: str, policy: RedactionPolicy) -> tuple[str, bool]:
    """Redact one JSONL line while preserving valid JSON structure when parseable."""
    stripped = raw_line.strip()
    if not stripped:
        return raw_line, False
    ev, err = host_capability_registry.parse_kiro_jsonl_line(stripped)
    if err is None and ev is not None:
        redacted_ev, was_redacted = policy.redact(ev)
        if not was_redacted:
            return raw_line, False
        # Do not inject extra keys that could alter downstream event shape unnecessarily
        redacted_ev.pop("redacted", None)
        suffix = "\n" if raw_line.endswith("\n") else ""
        return json.dumps(redacted_ev) + suffix, True
    redacted_text, was_redacted = _redact_kiro_text(raw_line, policy)
    return redacted_text, was_redacted


def _effective_kiro_return_code(
    classification: host_capability_registry.KiroStreamClassification,
) -> int:
    """Map fail-closed Kiro stream classification to an unambiguous return code."""
    if classification.ok:
        return 0
    if (
        classification.classification
        == host_capability_registry.KIRO_OUTCOME_MCP_STARTUP_FAILED
    ):
        return host_capability_registry.KIRO_EXIT_MCP_STARTUP_FAILED
    if (
        classification.classification
        == host_capability_registry.KIRO_OUTCOME_UNAVAILABLE_AGENT_OR_MODE
    ):
        return host_capability_registry.KIRO_EXIT_UNAVAILABLE_AGENT_OR_MODE
    if classification.classification == host_capability_registry.KIRO_OUTCOME_TIMEOUT:
        return 124
    if (
        classification.classification
        == host_capability_registry.KIRO_OUTCOME_INTERRUPTED
    ):
        return 130
    if classification.exit_code != 0:
        return int(classification.exit_code)
    return 1


def _build_redaction_policy(
    *,
    env: Mapping[str, str],
    extra_secrets: Sequence[str] = (),
) -> RedactionPolicy:
    secrets_list: list[str] = list(extra_secrets)
    api_key = str(env.get("KIRO_API_KEY") or "").strip()
    if api_key:
        secrets_list.append(api_key)
    return host_capability_registry.build_kiro_redaction_policy(
        extra_secrets=secrets_list
    )


def _augment_policy_with_secret_scanner(base: RedactionPolicy) -> RedactionPolicy:
    """Augment `base` with canonical secret-scanner regex rules when boundary redaction flags a leak."""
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


_KIRO_SESSION_UNAVAILABLE_RE = re.compile(
    r"unknown session|no session found", re.IGNORECASE
)


def _is_kiro_session_unavailable(
    classification_summary: Mapping[str, Any],
    terminal_event: Mapping[str, Any] | None = None,
) -> bool:
    """Return True when Kiro failed with a run_error indicating an unavailable session."""
    if (
        classification_summary.get("classification")
        != host_capability_registry.KIRO_OUTCOME_RUN_ERROR
    ):
        return False
    raw_code = classification_summary.get("error_code")
    if not (isinstance(raw_code, str) and raw_code.strip()) and isinstance(
        terminal_event, Mapping
    ):
        raw_code = terminal_event.get("code")
        if not (isinstance(raw_code, str) and raw_code.strip()):
            nested_data = terminal_event.get("data")
            if isinstance(nested_data, Mapping):
                raw_code = nested_data.get("code")
    if isinstance(raw_code, str) and raw_code.strip().lower() == "session_not_found":
        return True
    err_msg = classification_summary.get("error_message")
    if isinstance(err_msg, str) and _KIRO_SESSION_UNAVAILABLE_RE.search(err_msg):
        return True
    return False


def _lane_kiro_paths(
    state: Mapping[str, Any],
    run_dir: Path,
    item: Mapping[str, Any],
    work_dir: str | None,
    *,
    is_verifier: bool,
    attempt_no: int,
    resume_session_id: str | None = None,
) -> tuple[Path, Path, Path]:
    """Return `(scratch_root, lane_kiro_home, lane_home)` strictly inside lane/run scratch."""
    run_id = str(state.get("run_id") or "run-kiro")
    id6 = str(item.get("id6") or "item")
    if work_dir:
        boundary_resolved = (
            Path(work_dir).resolve() / LANE_SCRATCH_SUBDIR / run_id
        ).resolve()
        default_scratch_root = boundary_resolved / id6
    else:
        boundary_resolved = (run_dir / "sessions").resolve()
        default_scratch_root = boundary_resolved / f"kiro-lane-{id6}"

    scratch_root = default_scratch_root
    if not is_verifier and resume_session_id:
        recorded_map = state.get("kiro_session_scratch")
        if isinstance(recorded_map, Mapping):
            raw_candidate = recorded_map.get(resume_session_id)
            if (
                isinstance(raw_candidate, (str, os.PathLike))
                and str(raw_candidate).strip()
            ):
                ignore_reason: str | None = None
                candidate_resolved: Path | None = None
                try:
                    candidate_resolved = Path(str(raw_candidate)).expanduser().resolve()
                except (OSError, RuntimeError):
                    ignore_reason = "invalid-path"
                if ignore_reason is None and candidate_resolved is not None:
                    if not candidate_resolved.is_relative_to(boundary_resolved):
                        ignore_reason = "outside-boundary"
                    elif not candidate_resolved.is_dir():
                        ignore_reason = "missing-directory"
                    else:
                        scratch_root = candidate_resolved
                if ignore_reason is not None:
                    with contextlib.suppress(Exception):
                        append_jsonl(
                            run_dir / "events.jsonl",
                            {
                                "at": utc_now(),
                                "event": "kiro-session-scratch-binding-ignored",
                                "id6": item.get("id6"),
                                "attempt": attempt_no,
                                "session_id": resume_session_id,
                                "reason": ignore_reason,
                            },
                        )

    if is_verifier:
        lane_kiro_home = scratch_root / "kiro_home_verify" / f"attempt-{attempt_no}"
        lane_home = scratch_root / "home_verify" / f"attempt-{attempt_no}"
    else:
        lane_kiro_home = scratch_root / "kiro_home"
        lane_home = scratch_root / "home"

    for d in (scratch_root, lane_kiro_home, lane_home):
        d.mkdir(parents=True, exist_ok=True)
    return scratch_root, lane_kiro_home, lane_home


# ---------------------------------------------------------------------------
# Core Kiro CLI V3 turn execution (E-03, E-04)
# ---------------------------------------------------------------------------


def run_kiro_turn(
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
    log_suffix: str = "",
    label_suffix: str = "",
    work_dir: str | None = None,
    tracker: StreamTracker | None = None,
    telemetry_phase: str = runner_shared.TELEMETRY_PHASE_EXECUTE,
    registry: host_capability_registry.HostCapabilityRegistry | None = None,
    version_runner: Any = None,
    now: Any = None,
) -> tuple[int, str | None, Path, list[str]]:
    """Execute one Kiro CLI V3 headless `stream-json` turn with fail-closed containment.

    Returns the unified 4-tuple `(returncode, session_id, log_path, argv)`.
    Never returns `0` when terminal classification is not `completed` (including exit 0
    with terminal `runError`, exit 3, exit 4, timeout, malformed JSONL, or missing terminal).
    """
    del label_suffix
    options = state.get("options", {}) or {}
    kiro_bin = resolve_kiro(options.get("kiro_executable") or options.get("kiro"))
    prompt_text = prompt_path.read_text(encoding="utf-8")
    timeout = options.get("timeout", DEFAULT_TIMEOUT)
    agent_dir = str(Path(work_dir or state["repo"]).expanduser().resolve())
    isolated_turn = bool(work_dir)
    is_argv_probe = bool(getattr(host_sandbox_profile, "_CAPTURING_TURN_ARGV", False))

    if is_verifier and (session_id or use_continue):
        raise DriverError(
            "Refusing to launch Kiro verifier turn with an inherited session_id or continue flag "
            "(spec 72zaw-gop28 R-03: verification must always run in a fresh session)."
        )

    effective_resume_id: str | None = None
    if not fresh_session and not is_verifier and session_id:
        validate_kiro_resume_worktree(state, session_id, agent_dir)
        effective_resume_id = str(session_id).strip()

    add_dirs = runner_shared.normalize_add_dirs(options.get("add_dirs"))
    sandbox_requested = bool(options.get("sandbox", False))
    if sandbox_requested and add_dirs:
        raise SandboxProfileError(
            "Kiro --sandbox cannot be combined with --add-dir: sandbox containment isolates "
            "filesystem access to the lane worktree and cannot safely grant external directories."
        )

    if not is_argv_probe:
        preflight_kiro_qualification(
            executable=kiro_bin,
            require_sandbox=sandbox_requested,
            require_isolated_auth=True,
            require_api_key=True,
            registry=registry,
            version_runner=version_runner,
            env=os.environ,
            now=now,
            item_id=str(item.get("id6") or "kiro-turn"),
        )

    scratch_root, lane_kiro_home, lane_home = _lane_kiro_paths(
        state,
        run_dir,
        item,
        work_dir,
        is_verifier=is_verifier,
        attempt_no=attempt_no,
        resume_session_id=effective_resume_id,
    )

    custom_agent = (
        options.get("verifier_agent")
        if is_verifier and options.get("verifier_agent")
        else (None if is_verifier else options.get("agent"))
    )
    agent_name, trust_tools, policy_path = materialize_kiro_lane_policy(
        scratch_root=scratch_root,
        kiro_home=lane_kiro_home,
        agent_dir=Path(agent_dir),
        is_verifier=is_verifier,
        add_dirs=add_dirs,
        custom_agent_name=str(custom_agent) if custom_agent else None,
    )

    is_review = item.get("action") == "review"
    effective_effort = (
        options.get("review_effort")
        if (is_review and options.get("review_effort"))
        else options.get("effort")
    )
    model_flag = options.get("explicit_model")
    if model_flag is None and "explicit_model" not in options:
        model_flag = options.get("model")

    argv_prompt, indirected_prompt_path = runner_shared.bound_prompt_for_argv(
        prompt_text, agent_dir=agent_dir
    )

    argv = host_capability_registry.build_kiro_v3_argv(
        argv_prompt,
        executable=kiro_bin,
        resume_id=effective_resume_id,
        agent=agent_name,
        model=str(model_flag) if model_flag else None,
        effort=str(effective_effort) if effective_effort else None,
        mode=str(options["mode"]) if options.get("mode") else None,
        trust_tools=trust_tools,
        require_mcp_startup=bool(options.get("require_mcp_startup", False)),
        sandbox=sandbox_requested,
    )

    argv = _apply_execution_profile(state, item, argv, agent_dir, work_dir)

    output_mode = options.get("output_mode", "clean")
    verbosity = int(options.get("verbosity") or 0)
    pal = Palette(should_color(sys.stdout), use_unicode=should_unicode(sys.stdout))
    log_path = attempt_log_path(run_dir, item, attempt_no, suffix=log_suffix)
    log_path.parent.mkdir(parents=True, exist_ok=True)

    from agent_workflows import config as _config
    from agent_workflows import git_commit_helper as _gch
    from agent_workflows import ipd_lifecycle

    child_env = pinned_child_env()
    runner_shared.scrub_driver_restart_env(child_env)
    child_env.pop("PWD", None)
    child_env.pop("OLDPWD", None)

    # Isolate KIRO_HOME inside lane-local scratch ALWAYS so sessions, leases, logs, and
    # lane-local agent policies never touch ~/.kiro/. When KIRO_API_KEY is present, also
    # isolate HOME and XDG_* inside lane_home; when authenticating via user CLI login
    # (IAM Identity Center, spec 72zaw-gop28 D-4 amended), preserve HOME/XDG_* so Kiro can
    # read its credential store (~/.local/share/kiro-cli/data.sqlite3) while AW_HOME and
    # AW_CONFIG_DIR remain strictly isolated below.
    live_api_key = os.environ.get("KIRO_API_KEY")
    child_env["KIRO_HOME"] = str(lane_kiro_home)
    if live_api_key:
        child_env["HOME"] = str(lane_home)
        child_env["XDG_CONFIG_HOME"] = str(lane_home / ".config")
        child_env["XDG_DATA_HOME"] = str(lane_home / ".local" / "share")
        child_env["XDG_CACHE_HOME"] = str(lane_home / ".cache")
        for xdg_dir in (
            Path(child_env["XDG_CONFIG_HOME"]),
            Path(child_env["XDG_DATA_HOME"]),
            Path(child_env["XDG_CACHE_HOME"]),
        ):
            xdg_dir.mkdir(parents=True, exist_ok=True)
        child_env["KIRO_API_KEY"] = live_api_key
    else:
        child_env.pop("KIRO_API_KEY", None)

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

    kiro_runner_trailer = getattr(_gch, "RUNNER_KIRO_RUN", KIRO_HOST_LABELS.command)
    _gch.export_agent_child_env(
        child_env,
        Path(agent_dir),
        runner=kiro_runner_trailer,
        model=str(model_flag or options.get("model") or "") or None,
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

    redaction_policy = _build_redaction_policy(env=os.environ)

    if isolated_turn:
        lane_containment.record_host_posture(
            run_dir,
            item,
            attempt_no,
            _kiro_posture_record(
                agent_name=agent_name,
                trust_tools=trust_tools,
                policy_path=policy_path,
                sandbox_enabled=sandbox_requested,
                add_dirs=add_dirs,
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
        host="kiro",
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

    redacted_stdout_lines: list[str] = []
    stderr_chunks: list[str] = []
    any_redacted = False
    raw_rc = 1
    timed_out = False
    interrupted = False
    started_mono = time.monotonic()

    try:
        with (
            runner_shared.turn_telemetry(
                run_dir,
                telemetry_identity,
                repo=state.get("repo"),
                extra_context={"model": options.get("model")},
            ),
            log_path.open("w", encoding="utf-8") as log,
        ):
            process = runner_shutdown.track_child(
                subprocess.Popen(argv, **popen_kwargs)
            )
            if process.stdout is None:
                terminate_process(process)
                raise DriverError("Failed to open child kiro-cli stdout stream")

            def _drain_stderr() -> None:
                if process.stderr is None:
                    return
                try:
                    for chunk in process.stderr:
                        stderr_chunks.append(chunk)
                except Exception:
                    pass

            stderr_thread = threading.Thread(
                target=_drain_stderr, name="kiro-stderr-drain", daemon=True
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
                detector=is_kiro_safe_checkpoint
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
                        runner="kiro",
                        model=runner_shared.launch_model_for_role(
                            options, role="execute"
                        )[0]
                        or None,
                        variant=options.get("effort"),
                        run_dir=run_dir,
                        state=state,
                    ) as statusline,
                    watchdog,
                    force_watch,
                    escalation_watch,
                    turn_bounds,
                ):
                    for raw_line in runner_shutdown.iter_process_stdout(process.stdout):
                        safe_line, line_redacted = _redact_kiro_jsonl_line(
                            raw_line, redaction_policy
                        )
                        if line_redacted:
                            any_redacted = True
                        redacted_stdout_lines.append(safe_line)
                        log.write(safe_line)
                        log.flush()
                        statusline.touch("stdout")
                        watchdog.touch()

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

                        if not statusline.model:
                            live_model = extract_stream_event_model(safe_line)
                            if live_model:
                                statusline.update_model(live_model)
                                state["_observed_model"] = live_model

                        display_repo_root = state.get("repo") or agent_dir
                        if output_mode == "raw":
                            sys.stdout.write(safe_line)
                            sys.stdout.flush()
                            if tracker is not None:
                                render_kiro_event(
                                    safe_line,
                                    pal,
                                    verbosity=verbosity,
                                    repo_root=display_repo_root,
                                    work_dir=work_dir,
                                    tracker=tracker,
                                )
                        elif output_mode == "clean":
                            rendered = render_kiro_event(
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
                            render_kiro_event(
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
                    stalled_sid = extract_session_id(log_path) or effective_resume_id
                    raise StallTimeout(
                        f"Kiro child turn stalled: no output for {timeout_val}s",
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
                stalled_sid = extract_session_id(log_path) or effective_resume_id
                raise StallTimeout(
                    f"Kiro child turn stalled: no output for {timeout_val}s",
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

    # Redact captured stdout and stderr through BOTH RedactionPolicy and host_runner.redact_worker_output (R-04).
    raw_stderr = "".join(stderr_chunks)
    redacted_stderr, stderr_redacted = _redact_kiro_text(raw_stderr, redaction_policy)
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

    # If the secondary security_hardening check flagged any residual leak, scrub with
    # canonical secret-scanner rules while preserving JSONL line structure.
    effective_redaction_policy = redaction_policy
    if hasattr(boundary_result, "ok") and not getattr(boundary_result, "ok", True):
        any_redacted = True
        effective_redaction_policy = _augment_policy_with_secret_scanner(
            redaction_policy
        )
        scrubbed_lines: list[str] = []
        for line in final_stdout.splitlines(keepends=True):
            scrubbed_line, _ = _redact_kiro_jsonl_line(line, effective_redaction_policy)
            scrubbed_lines.append(scrubbed_line)
        final_stdout = "".join(scrubbed_lines)
        final_stderr, _ = _redact_kiro_text(final_stderr, effective_redaction_policy)
        log_path.write_text(final_stdout, encoding="utf-8")

    if final_stderr.strip():
        stderr_log_path = log_path.with_suffix(".stderr.log")
        stderr_log_path.write_text(final_stderr, encoding="utf-8")

    classification = host_capability_registry.classify_kiro_jsonl_stream(
        final_stdout,
        raw_rc,
        stderr=final_stderr,
        timed_out=timed_out,
        interrupted=interrupted,
    )
    safe_error_msg, err_redacted = _redact_kiro_text(
        classification.error_message, effective_redaction_policy
    )
    if err_redacted:
        any_redacted = True

    effective_rc = _effective_kiro_return_code(classification)
    captured_session_id = (
        classification.session_id
        or extract_session_id(log_path)
        or (None if (fresh_session or is_verifier) else effective_resume_id)
    )

    if captured_session_id and not is_verifier:
        state.setdefault("kiro_session_worktrees", {})[captured_session_id] = agent_dir
        item["kiro_session_worktree"] = agent_dir
        if classification.ok:
            state.setdefault("kiro_session_scratch", {})[captured_session_id] = str(
                scratch_root
            )

    terminal_error_code: str | None = None
    if isinstance(classification.terminal_event, Mapping):
        raw_code = classification.terminal_event.get("code")
        if not (isinstance(raw_code, str) and raw_code.strip()):
            nested_data = classification.terminal_event.get("data")
            if isinstance(nested_data, Mapping):
                raw_code = nested_data.get("code")
        if isinstance(raw_code, str) and raw_code.strip():
            safe_code, code_redacted = _redact_kiro_text(
                raw_code.strip(), effective_redaction_policy
            )
            if code_redacted:
                any_redacted = True
            terminal_error_code = safe_code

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
    }
    if terminal_error_code:
        cls_summary["error_code"] = terminal_error_code
    item["last_kiro_classification"] = cls_summary
    attempts = item.get("attempts")
    if isinstance(attempts, list) and attempts and isinstance(attempts[-1], dict):
        key_prefix = "verify_kiro" if is_verifier else "kiro"
        attempts[-1][f"{key_prefix}_classification"] = classification.classification
        attempts[-1][f"{key_prefix}_raw_exit_code"] = raw_rc
        attempts[-1][f"{key_prefix}_error"] = safe_error_msg[:500]
        attempts[-1][f"{key_prefix}_redacted"] = any_redacted

    with contextlib.suppress(Exception):
        append_jsonl(
            run_dir / "events.jsonl",
            {
                "at": utc_now(),
                "event": "kiro-turn-classified",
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
            },
        )

    if not classification.ok:
        detail = safe_error_msg or f"classification={classification.classification}"
        print(
            pal(
                f"  ! IPD {item.get('id6', '')} Kiro turn failed "
                f"({classification.classification}, raw_exit={raw_rc}): {detail}",
                "red",
            ),
            file=sys.stderr,
            flush=True,
        )

    return effective_rc, captured_session_id, log_path, argv


# ---------------------------------------------------------------------------
# HostQueueBinding and shared queue delegation (E-02)
# ---------------------------------------------------------------------------


def _build_host_queue_binding() -> runner_shared.HostQueueBinding:
    """Build Kiro's per-call HostQueueBinding with late-bound module collaborators."""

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
        attempts_pre = item.get("attempts")
        active_attempt_pre = (
            attempts_pre[-1]
            if isinstance(attempts_pre, list)
            and attempts_pre
            and isinstance(attempts_pre[-1], dict)
            else None
        )
        initial_dispatch: dict[str, Any] | None = None
        if active_attempt_pre is not None:
            existing_dispatches = active_attempt_pre.get("turn_dispatches")
            if (
                isinstance(existing_dispatches, list)
                and existing_dispatches
                and isinstance(existing_dispatches[-1], dict)
                and not existing_dispatches[-1].get("ended_at")
            ):
                initial_dispatch = existing_dispatches[-1]
            else:
                initial_dispatch = runner_shared.record_turn_dispatch(
                    run_dir=run_dir,
                    state=state,
                    item=item,
                    attempt=active_attempt_pre,
                    attempt_no=attempt_no,
                    log_suffix="",
                    vpre=None,
                    save_state_fn=None,
                    append_jsonl_fn=append_jsonl,
                    strict_suffix=True,
                )
        rc, captured_sid, log_path, argv = run_kiro_turn(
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
        cls_info = item.get("last_kiro_classification") or {}
        if rc != 0 or cls_info.get("ok") is False:
            attempts = item.get("attempts")
            current_attempt = (
                attempts[-1]
                if isinstance(attempts, list)
                and attempts
                and isinstance(attempts[-1], dict)
                else None
            )
            resumed_sid = str(session_id).strip() if session_id else ""
            if resumed_sid and _is_kiro_session_unavailable(cls_info):
                primary_prompt_raw = (
                    current_attempt.get("prompt")
                    if current_attempt is not None
                    else None
                )
                is_primary_prompt = False
                if isinstance(primary_prompt_raw, str) and primary_prompt_raw.strip():
                    with contextlib.suppress(OSError):
                        is_primary_prompt = (
                            Path(prompt_path).expanduser().resolve()
                            == Path(primary_prompt_raw).expanduser().resolve()
                        )
                already_retried = bool(
                    current_attempt is not None
                    and current_attempt.get("kiro_fresh_session_retry")
                )
                if item.get("action") != "review":
                    no_retry_reason: str | None = "not-a-review"
                elif not is_primary_prompt:
                    no_retry_reason = "not-the-primary-prompt"
                elif already_retried:
                    no_retry_reason = "already-retried"
                else:
                    no_retry_reason = None

                err_msg = str(cls_info.get("error_message") or f"Kiro turn exited {rc}")
                if no_retry_reason is not None:
                    if current_attempt is not None:
                        current_attempt["log"] = str(log_path)
                        current_attempt["argv"] = list(argv)
                        if captured_sid:
                            current_attempt["session_id"] = captured_sid
                    with contextlib.suppress(Exception):
                        append_jsonl(
                            run_dir / "events.jsonl",
                            {
                                "at": utc_now(),
                                "event": "kiro-resume-session-unavailable",
                                "id6": item.get("id6"),
                                "attempt": attempt_no,
                                "session_id": resumed_sid,
                                "error_message": err_msg[:300],
                                "recovery": "none",
                                "reason": no_retry_reason,
                            },
                        )
                    cls_name = cls_info.get("classification") or f"exit-{rc}"
                    raise HostSpawnError(
                        f"Kiro terminal failure ({cls_name}): "
                        f"resumed Kiro session {resumed_sid} is unavailable ({err_msg})"
                    )

                # Clear every stale reference to the unavailable session before retrying.
                if state.get(runner_shared.REVIEW_SWEEP_SESSION_KEY) == resumed_sid:
                    state[runner_shared.REVIEW_SWEEP_SESSION_KEY] = None
                    state.pop("review_sweep_session_host", None)
                    state.pop("review_sweep_session_at", None)
                    state.pop("review_sweep_set", None)
                set_sessions = state.get("set_sessions")
                if isinstance(set_sessions, dict):
                    for set_key in [
                        k for k, v in set_sessions.items() if v == resumed_sid
                    ]:
                        set_sessions.pop(set_key, None)
                if state.get("session_id") == resumed_sid:
                    state["session_id"] = None
                for map_key in (
                    "kiro_session_worktrees",
                    "kiro_session_scratch",
                    "session_turn_counts",
                ):
                    mapping = state.get(map_key)
                    if isinstance(mapping, dict):
                        mapping.pop(resumed_sid, None)
                item.pop("kiro_session_worktree", None)

                retry_at = utc_now()
                runner_shared.finalize_turn_dispatch(
                    initial_dispatch,
                    log_path=log_path,
                    exit_code=rc,
                    outcome="failed",
                    ended_at=retry_at,
                )
                if current_attempt is not None:
                    current_attempt["kiro_fresh_session_retry"] = {
                        "unavailable_session_id": resumed_sid,
                        "at": retry_at,
                    }
                fresh_dispatch = runner_shared.record_turn_dispatch(
                    run_dir=run_dir,
                    state=state,
                    item=item,
                    attempt=current_attempt,
                    attempt_no=attempt_no,
                    log_suffix="fresh-session",
                    vpre=None,
                    started_at=retry_at,
                    save_state_fn=None,
                    append_jsonl_fn=append_jsonl,
                    strict_suffix=True,
                )
                save_state(run_dir, state)
                with contextlib.suppress(Exception):
                    append_jsonl(
                        run_dir / "events.jsonl",
                        {
                            "at": retry_at,
                            "event": "kiro-resume-session-unavailable",
                            "id6": item.get("id6"),
                            "attempt": attempt_no,
                            "session_id": resumed_sid,
                            "error_message": err_msg[:300],
                            "recovery": "fresh-session-retry",
                        },
                    )
                pal = Palette(
                    should_color(sys.stderr), use_unicode=should_unicode(sys.stderr)
                )
                print(
                    pal(
                        f"  ! IPD {item.get('id6', '')} resumed Kiro session {resumed_sid} "
                        "is unavailable; cleared stale session references and retrying review "
                        "once in a fresh session",
                        "yellow",
                    ),
                    file=sys.stderr,
                    flush=True,
                )

                rc, captured_sid, log_path, argv = run_kiro_turn(
                    state,
                    run_dir,
                    item,
                    prompt_path,
                    attempt_no,
                    session_id=None,
                    use_continue=False,
                    fresh_session=True,
                    is_verifier=False,
                    log_suffix="fresh-session",
                    label_suffix="",
                    work_dir=str(work_dir) if work_dir is not None else None,
                    tracker=tracker,
                    telemetry_phase=runner_shared.TELEMETRY_PHASE_EXECUTE,
                )
                cls_info = item.get("last_kiro_classification") or {}
                fresh_ok = rc == 0 and cls_info.get("ok") is not False
                runner_shared.finalize_turn_dispatch(
                    fresh_dispatch,
                    log_path=log_path,
                    exit_code=rc,
                    outcome="succeeded" if fresh_ok else "failed",
                    ended_at=utc_now(),
                )
                save_state(run_dir, state)
                if fresh_ok:
                    return rc, captured_sid, log_path, argv

            runner_shared.finalize_turn_dispatch(
                initial_dispatch,
                log_path=log_path,
                exit_code=rc,
                outcome="failed",
                ended_at=utc_now(),
            )
            if current_attempt is not None:
                current_attempt["log"] = str(log_path)
                current_attempt["argv"] = list(argv)
                if captured_sid:
                    current_attempt["session_id"] = captured_sid
            cls_name = cls_info.get("classification") or f"exit-{rc}"
            err_msg = cls_info.get("error_message") or f"Kiro turn exited {rc}"
            raise HostSpawnError(f"Kiro terminal failure ({cls_name}): {err_msg}")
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
        v_rc, v_sid, v_log, v_argv = run_kiro_turn(
            state,
            run_dir,
            item,
            v_prompt_file,
            attempt_no,
            session_id=None,
            use_continue=False,
            fresh_session=True,
            is_verifier=True,
            log_suffix="verify",
            label_suffix="verification",
            work_dir=str(work_dir) if work_dir is not None else None,
            tracker=tracker,
            telemetry_phase=runner_shared.TELEMETRY_PHASE_VALIDATE,
        )
        cls_info = item.get("last_kiro_classification") or {}
        if v_rc != 0 or cls_info.get("ok") is False:
            attempts = item.get("attempts")
            if (
                isinstance(attempts, list)
                and attempts
                and isinstance(attempts[-1], dict)
            ):
                attempts[-1]["verify_log"] = str(v_log)
            cls_name = cls_info.get("classification") or f"exit-{v_rc}"
            err_msg = cls_info.get("error_message") or f"Kiro verifier exited {v_rc}"
            raise HostSpawnError(f"Kiro verifier failure ({cls_name}): {err_msg}")
        return v_rc, v_sid, v_log, v_argv

    def _spawn_followup(req: runner_shared.FollowupTurnRequest) -> Any:
        return runner_shared.resume_via_launcher(
            run_kiro_turn,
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
        host_labels=KIRO_HOST_LABELS,
        host_key="kiro",
        driver_label="kiro",
        runner_label="kiro",
        spawn_executor=_spawn_executor,
        spawn_verifier=_spawn_verifier,
        spawn_followup=_spawn_followup,
        observe_host_model=None,
        driver_module=sys.modules[__name__],
        raw_launcher=run_kiro_turn,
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
    """Execute the queue through `runner_shared.run_queue_core` using Kiro's HostQueueBinding."""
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
# Run initialization (fail-closed V3 qualification before run creation)
# ---------------------------------------------------------------------------


def _verification_flag_tristate(args: argparse.Namespace) -> Optional[bool]:
    if getattr(args, "no_verify", False):
        return False
    return getattr(args, "validate", None)


def _extract_kiro_agent_and_sanitize_args(
    args: argparse.Namespace,
) -> tuple[str | None, argparse.Namespace]:
    """Separate Kiro `--agent <NAME>` from bare `--agent` machine output mode."""
    explicit_kiro_agent = getattr(args, "kiro_agent", None)
    raw_agent = getattr(args, "agent", None)
    kiro_agent: str | None = None
    if isinstance(explicit_kiro_agent, str) and explicit_kiro_agent.strip():
        kiro_agent = explicit_kiro_agent.strip()
    elif isinstance(raw_agent, str) and raw_agent.strip():
        kiro_agent = raw_agent.strip()

    sanitized = copy.copy(args)
    if isinstance(raw_agent, str):
        # Preserve `as_agent` cleanly while preventing initialize_run_core from treating
        # a string custom-agent name as `--as-agent`.
        setattr(sanitized, "agent", False)
    return kiro_agent, sanitized


def resolve_launch_profile(
    args: argparse.Namespace,
    *,
    kiro_agent: str | None = None,
    validate_tristate: bool | None = None,
) -> runner_profiles.ResolvedLaunch:
    """Resolve Kiro launch profile fields once before any durable run side effect (`72zaw-gop28` R-07).

    Delegates precedence (`explicit > named profile > per-runner default > host default`)
    to `agent_workflows.runner_profiles.resolve`, preserving Kiro's exact `--effort`, `--model`,
    `--agent`, `validate`, and `execution_profile` fields for frozen replay.
    """
    try:
        cfg = runner_profiles.load()
        requested_profile = getattr(
            args, "profile", None
        ) or runner_profiles.state_profile_for_action(
            cfg, "kiro", getattr(args, "action", None)
        )
        return runner_profiles.resolve(
            cfg,
            runner="kiro",
            profile=requested_profile,
            model=getattr(args, "model", None),
            agent=kiro_agent,
            effort=getattr(args, "effort", None),
            validate=validate_tristate,
        )
    except runner_profiles.RunnerProfileError as exc:
        raise DriverError(f"runner profile: {exc}") from exc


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


def initialize_run(
    args: argparse.Namespace,
    *,
    registry: host_capability_registry.HostCapabilityRegistry | None = None,
    version_runner: Any = None,
    now: Any = None,
) -> Path:
    """Validate Kiro profile and V3 qualification fail-closed, then freeze a durable run via `initialize_run_core`."""
    runner_shared.refuse_contradictory_verification_flags(args)
    kiro_agent, init_args = _extract_kiro_agent_and_sanitize_args(args)
    validate_tristate = _verification_flag_tristate(init_args)
    resolved_launch = resolve_launch_profile(
        init_args,
        kiro_agent=kiro_agent,
        validate_tristate=validate_tristate,
    )

    kiro_bin = resolve_kiro(
        getattr(init_args, "kiro_executable", None) or getattr(init_args, "kiro", None)
    )
    add_dirs = runner_shared.normalize_add_dirs(getattr(init_args, "add_dirs", None))
    sandbox_requested = bool(getattr(init_args, "sandbox", False))
    execution_profile = (
        getattr(init_args, "execution_profile", None)
        or resolved_launch.execution_profile
    )

    if sandbox_requested and add_dirs:
        raise DriverError(
            "Kiro --sandbox cannot be combined with --add-dir: sandbox containment isolates "
            "filesystem access to the lane worktree."
        )
    if (
        execution_profile
        and str(execution_profile).strip().lower() == "hardened"
        and add_dirs
    ):
        raise DriverError(
            "The hardened execution profile cannot be combined with --add-dir."
        )

    # Fail-closed V3 qualification + KIRO_HOME auth preflight BEFORE creating any run directory (R-01, R-05).
    raw_selectors = getattr(init_args, "plans", None) or getattr(
        init_args, "selectors", None
    )
    preflight_item_label = (
        " ".join(str(s) for s in raw_selectors if str(s).strip())
        if isinstance(raw_selectors, (list, tuple)) and raw_selectors
        else "kiro-run"
    )
    caps, _verdict = preflight_kiro_qualification(
        executable=kiro_bin,
        require_sandbox=sandbox_requested,
        require_isolated_auth=True,
        require_api_key=True,
        registry=registry,
        version_runner=version_runner,
        env=os.environ,
        now=now,
        item_id=preflight_item_label,
    )

    if execution_profile is not None:
        try:
            select_execution_profile(str(execution_profile), caps)
        except (HardModeUnavailableError, SandboxProfileError) as exc:
            raise DriverError(str(exc)) from exc

    validate_enabled = bool(resolved_launch.validate)
    cli_model = getattr(init_args, "model", None)
    resolved_model = resolved_launch.model
    raw_review_effort = getattr(init_args, "review_effort", None)
    timeout_val = getattr(init_args, "timeout", DEFAULT_TIMEOUT) or DEFAULT_TIMEOUT

    host_options: dict[str, Any] = {
        "kiro_executable": kiro_bin,
        "model": resolved_model,
        "explicit_model": resolved_model,
        "effort": resolved_launch.effort,
        **(
            {"review_effort": raw_review_effort}
            if raw_review_effort is not None
            else {}
        ),
        "agent": resolved_launch.agent,
        "mode": getattr(init_args, "mode", None),
        "sandbox": sandbox_requested,
        "require_mcp_startup": bool(getattr(init_args, "require_mcp_startup", False)),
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
            host="kiro",
            model=resolved_model or "kiro-default",
            model_source=(
                "cli-argument"
                if cli_model
                else ("runner-profile" if resolved_model else "host-default")
            ),
            resolve_card=False,
        ),
    }

    run_dir = runner_shared.initialize_run_core(
        init_args,
        host="kiro",
        driver_path=Path(__file__),
        host_options=host_options,
        labels=KIRO_HOST_LABELS,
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

    # Freeze the verified qualification capability snapshot obtained for this exact executable.
    state = load_state(run_dir)
    state["host_capabilities"] = {
        "host": "kiro",
        "observed_at": utc_now(),
        "descriptor": caps.to_dict(),
    }
    state.setdefault("kiro_session_worktrees", {})
    state.setdefault("kiro_session_scratch", {})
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
    kiro_bin = resolve_kiro(
        getattr(args, "kiro_executable", None) or getattr(args, "kiro", None)
    )
    sandbox_requested = bool(getattr(args, "sandbox", False))
    preflight_kiro_qualification(
        executable=kiro_bin,
        require_sandbox=sandbox_requested,
        require_isolated_auth=True,
        require_api_key=True,
        env=os.environ,
        item_id=str(getattr(args, "target", None) or "kiro-audit"),
    )
    options: dict[str, Any] = {
        "kiro_executable": kiro_bin,
        "auto": True,
        "sandbox": sandbox_requested,
    }
    if getattr(args, "model", None):
        options["model"] = args.model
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
        return run_kiro_turn(
            state,
            run_dir,
            item,
            prompt_path,
            1,
            session_id=None,
            use_continue=False,
            fresh_session=True,
            is_verifier=True,
            log_suffix="audit",
            label_suffix="audit",
            work_dir=work_dir,
            telemetry_phase=runner_shared.TELEMETRY_PHASE_VALIDATE,
        )

    return runner_shared.handle_audit_command(
        args,
        labels=KIRO_HOST_LABELS,
        options=options,
        launch_audit_turn=_launch_audit_turn,
        mint_run_dir=runner_shared.mint_run_dir,
        build_prompt_fn=build_verifier_prompt,
        allocate_worktree_fn=runner_shared.allocate_isolation_worktree,
    )


def handle_stop_command(args: argparse.Namespace) -> int:
    return runner_shared.handle_stop_command(
        args,
        labels=KIRO_HOST_LABELS,
        resolve_run_dir_fn=resolve_run_dir,
    )


def install_stop_triggers(run_dir: Path) -> dict[str, str]:
    return runner_shared.install_stop_triggers(run_dir, labels=KIRO_HOST_LABELS)


# ---------------------------------------------------------------------------
# CLI parsers and entry points (`main` and `main_prompt`)
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="aw kiro run",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description=(
            "Autonomous Kiro CLI V3 driver for Implementation Plan Documents (IPDs).\n\n"
            "Executes approved plans and reviews to-review plans in isolated git worktrees\n"
            "through the shared runner engine, requiring current Kiro CLI V3 qualification\n"
            "evidence and fail-closed lane containment."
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
            "Create a durable queue of IPDs and execute or review them with Kiro CLI V3.\n\n"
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
        "--kiro",
        "--kiro-executable",
        dest="kiro_executable",
        default=None,
        help="Path to kiro-cli V3 executable (default: kiro-cli on PATH)",
    )
    start.add_argument(
        "--model",
        default=None,
        help="Kiro model identifier (passed via --model)",
    )
    start.add_argument(
        "--effort",
        default=None,
        help="Reasoning effort level passed to Kiro CLI V3 via --effort",
    )
    start.add_argument(
        "--review-effort",
        dest="review_effort",
        default=None,
        help="Reasoning effort level used only for review turns",
    )
    start.add_argument(
        "--kiro-agent",
        dest="kiro_agent",
        default=None,
        help="Explicit Kiro custom-agent name (default: lane-local least-privilege policy)",
    )
    start.add_argument(
        "--mode",
        default=None,
        help="Optional Kiro CLI V3 --mode value",
    )
    start.add_argument(
        "--sandbox",
        action="store_true",
        default=False,
        help="Enable Kiro CLI V3 --sandbox (refuses fail-closed if unqualified or combined with --add-dir)",
    )
    start.add_argument(
        "--require-mcp-startup",
        dest="require_mcp_startup",
        action="store_true",
        default=False,
        help="Pass --require-mcp-startup so exit 3 fails the turn when a required MCP server fails",
    )
    start.add_argument(
        "--timeout",
        default=DEFAULT_TIMEOUT,
        help=f"Timeout per turn (default: {DEFAULT_TIMEOUT})",
    )
    start.add_argument(
        "--session",
        help="Optional Kiro session ID (only valid when resuming within the exact same worktree)",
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
        help="Create and display the durable queue without launching Kiro",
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
        nargs="?",
        const=True,
        default=None,
        help="Kiro custom-agent name, or emit aw.agent/v1 JSONL when passed bare",
    )
    start.add_argument(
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
        description="Resume an interrupted Kiro run or retry incomplete items.\n\n"
        + stopping_note,
    )
    resume.add_argument("run_id", help="Run ID or state directory path")
    resume.add_argument("--repo", default=".", help="Target Git repository root")
    resume.add_argument(
        "--kiro",
        "--kiro-executable",
        dest="kiro_executable",
        default=None,
        help="Path to kiro-cli V3 executable",
    )
    resume.add_argument("--model", default=None, help="Override Kiro model")
    resume.add_argument("--effort", default=None, help="Override Kiro effort level")
    resume.add_argument(
        "--review-effort",
        dest="review_effort",
        default=None,
        help="Override Kiro effort level for review turns",
    )
    resume.add_argument("--kiro-agent", dest="kiro_agent", default=None)
    resume.add_argument("--mode", default=None)
    resume.add_argument("--sandbox", action="store_true", default=None)
    resume.add_argument("--session", help="Optional Kiro session ID")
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
            argv, profile_request = runner_shared.extract_profile_clause(
                argv, host_cmd=KIRO_HOST_LABELS.command
            )
        except runner_shared.ProfileClauseError as exc:
            print(f"kiro_runipd: {exc}", file=sys.stderr)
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
            f"kiro_runipd: a profile ('as {named_profile}') cannot be named on '{args.command}'.",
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
                host="kiro",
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
                                run_dir, cmd="kiro run", exit_code=0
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
                            run_dir, cmd="kiro run", exit_code=rc
                        )
                        return rc

                    run_dir = initialize_run(args)
                    print(f"Run ID: {run_dir.name}")
                    print(f"State directory: {run_dir}")
                    if args.prepare_only:
                        print_status(run_dir)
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
                            target_host="kiro",
                            target_labels=KIRO_HOST_LABELS,
                            driver_path=Path(__file__),
                            default_host_options={
                                "kiro_executable": resolve_kiro(
                                    getattr(args, "kiro_executable", None)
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
                        state["kiro_session_worktrees"] = {}
                        state["kiro_session_scratch"] = {}
                        save_state(run_dir, state)
                        if switch_notice:
                            print(f"kiro_runipd: {switch_notice}", file=sys.stderr)
                    elif getattr(args, "model", None) is not None:
                        state = load_state(run_dir)
                        state.setdefault("options", {})["explicit_model"] = args.model
                        save_state(run_dir, state)
                    for opt_key, attr_name in (
                        ("stall_timeout", "stall_timeout"),
                        ("effort", "effort"),
                        ("review_effort", "review_effort"),
                        ("max_items_per_session", "max_items_per_session"),
                        ("kiro_executable", "kiro_executable"),
                        ("agent", "kiro_agent"),
                        ("mode", "mode"),
                        ("sandbox", "sandbox"),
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
                    resume_opts = state.get("options", {}) or {}
                    resume_caps, _resume_verdict = preflight_kiro_qualification(
                        executable=resolve_kiro(
                            resume_opts.get("kiro_executable")
                            or resume_opts.get("kiro")
                        ),
                        require_sandbox=bool(resume_opts.get("sandbox", False)),
                        require_isolated_auth=True,
                        require_api_key=True,
                        env=os.environ,
                        item_id="kiro-resume",
                    )
                    state["host_capabilities"] = {
                        "host": "kiro",
                        "observed_at": utc_now(),
                        "descriptor": resume_caps.to_dict(),
                    }
                    state.setdefault("kiro_session_worktrees", {})
                    state.setdefault("kiro_session_scratch", {})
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
                                actor_tool=KIRO_HOST_LABELS.id,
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
                            driver_label="kiro",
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
                exc, cmd="kiro run", run_dir=run_dir
            )
        print(f"kiro_runipd: {exc}", file=sys.stderr)
        _mark_killed_tab_status()
        return 2
    except (DriverError, HardModeUnavailableError, SandboxProfileError) as exc:
        if runner_shared.is_agent_mode(args):
            runner_shared.emit_agent_run_refusal_record(exc, cmd="kiro run")
        print(f"kiro_runipd: {exc}", file=sys.stderr)
        _mark_killed_tab_status()
        return 2
    except Exception as exc:
        _mark_killed_tab_status()
        return runner_shared.handle_unexpected_runner_failure(
            exc,
            prefix="kiro_runipd",
            cmd="kiro run",
            driver_label="kiro",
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
        prog="aw kiro prompt",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description=(
            "Run an ad-hoc prompt turn through Kiro CLI V3 with live streaming output, "
            "optional session continuation, optional worktree isolation, repeatable --add-dir "
            "allowlisting, and shared Turn-2 prompt audit (--audit / --verify-only).\n\n"
            "Transport-only contract: aw kiro prompt reports unverified transport completion "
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
        help="Literal inline prompt text (mutually exclusive with the positional prompt argument and -f/--file).",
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
        metavar="SESSION_ID",
        help="Continue an existing Kiro session ID in the same directory.",
    )
    parser.add_argument(
        "-c",
        "--continue",
        dest="use_continue",
        action="store_true",
        default=False,
        help="Continue an active session where permitted.",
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
        "--kiro",
        "--kiro-executable",
        dest="kiro_executable",
        default=None,
        metavar="PATH",
        help="Path to kiro-cli V3 executable (default: kiro-cli on PATH).",
    )
    parser.add_argument(
        "--model",
        default=None,
        metavar="MODEL",
        help="Kiro model identifier.",
    )
    parser.add_argument(
        "--effort",
        default=None,
        metavar="EFFORT",
        help="Kiro reasoning effort level.",
    )
    parser.add_argument(
        "--kiro-agent",
        dest="kiro_agent",
        default=None,
        metavar="AGENT",
        help="Explicit Kiro custom-agent name.",
    )
    parser.add_argument(
        "--mode",
        default=None,
        metavar="MODE",
        help="Optional Kiro CLI V3 --mode value.",
    )
    parser.add_argument(
        "--sandbox",
        action="store_true",
        default=False,
        help="Enable Kiro CLI V3 --sandbox (refuses fail-closed if unqualified or combined with --add-dir).",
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
                "Kiro CLI V3 requires an explicit --session <SESSION_ID> (--resume-id) bound "
                "to the same directory; bare --continue is not supported (refusing fail-closed "
                "rather than launching an unrelated fresh session)."
            )
        if (
            args.timeout is not None
            and lane_containment.parse_host_ceiling_seconds(args.timeout) is None
        ):
            raise DriverError(
                f"Invalid --timeout duration: {args.timeout!r} (expected e.g. 480m, 120s, 300)."
            )
        add_dirs = runner_shared.normalize_add_dirs(args.add_dirs)
        if args.sandbox and add_dirs:
            raise DriverError("Kiro --sandbox cannot be combined with --add-dir.")
        if args.audit_only:
            prompt_text = ""
        else:
            prompt_text = runner_shared.resolve_adhoc_prompt_text(
                args.prompt, args.file, text_arg=args.text
            )
        kiro_bin = resolve_kiro(args.kiro_executable)
        preflight_kiro_qualification(
            executable=kiro_bin,
            require_sandbox=bool(args.sandbox),
            require_isolated_auth=True,
            require_api_key=True,
            env=os.environ,
            item_id="kiro-prompt",
        )
    except (DriverError, HardModeUnavailableError, SandboxProfileError) as exc:
        print(f"kiro prompt: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130

    from agent_workflows import tab_status as _tab_status

    options: dict[str, Any] = {
        "kiro_executable": kiro_bin,
        "model": args.model,
        "explicit_model": args.model,
        "effort": args.effort,
        "agent": args.kiro_agent,
        "mode": args.mode,
        "sandbox": bool(args.sandbox),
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
        return run_kiro_turn(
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
        host_labels=KIRO_HOST_LABELS,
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
