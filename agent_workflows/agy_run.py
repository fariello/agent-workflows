#!/usr/bin/env python3
"""Unified multi-mode runner and skeptical validator for Antigravity (Gemini 3.7 Flash High).

Execute IPDs, author IPDs from specs, run prompt files, or execute raw prompts
using the Antigravity CLI, enforcing an automated two-turn skeptical validation
protocol to eliminate greenwashing and unverified completion claims.

This is the packaged core (runnernorm follow-up puot79e04): graduated from
``tools/agy_run.py`` and exposed as the non-colliding ``aw agy exec`` subcommand.
``tools/agy_run.py`` remains as a thin compat shim that re-exports this module.
(``aw agy run``/``runagy``/``runipd`` stay aliased to the separate multi-IPD queue
driver ``agy_runipd`` - this single-target multi-mode runner is genuinely distinct.)

Run this from anywhere inside the target repository.

Supported execution modes:
  1. IPD Mode (--ipd): Executes a pending Implementation Plan Document (IPD),
     then performs a skeptical post-execution audit in the same conversation session.
  2. Spec Mode (--spec): Authors a conformant IPD from a specification document using
     repository IPD tooling, then performs a completeness and conformance audit.
  3. File Mode (--file / -f): Executes an external prompt file (e.g. under .agents/prompts/),
     then verifies task execution in the same session.
  4. Prompt Mode (--prompt): Executes an inline prompt string (matching agy -c -p ergonomics),
     then verifies task execution in the same session.

Session continuity and isolation:
  - By default, Turn 1 resumes the project's most recent conversation session (--continue).
  - Pass --session-id / -s / -c to attach to a specific conversation ID.
  - Pass --new-session / -n to force a fresh, clean-slate session without inheriting context.
  - Turn 2 always runs in the exact session returned by Turn 1.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from agent_workflows.verifier_corroboration import agy_tool_name


class ScriptError(RuntimeError):
    """A user-actionable script failure."""


_DEFAULT_MODEL: str | None = None

# The prompt-preamble/audit files live at the repository's tools/awphysical/ (unchanged by
# this graduation). agy_run.py now lives under agent_workflows/, whose parent is the repo
# root, so resolve the prompt dir as <repo-root>/tools/awphysical rather than the (nonexistent)
# agent_workflows/awphysical a bare parent/"awphysical" would yield.
_PROMPT_DIR = Path(__file__).resolve().parent.parent / "tools" / "awphysical"
_IPD_EXECUTION_PREAMBLE_FILE = _PROMPT_DIR / "agy-execution-preamble.md"
_IPD_SELF_AUDIT_PROMPT_FILE = _PROMPT_DIR / "agy-self-audit-prompt.md"
_SPEC_PREAMBLE_FILE = _PROMPT_DIR / "agy-spec-preamble.md"
_SPEC_AUDIT_PROMPT_FILE = _PROMPT_DIR / "agy-spec-audit-prompt.md"
_GENERAL_PREAMBLE_FILE = _PROMPT_DIR / "agy-general-preamble.md"
_GENERAL_AUDIT_PROMPT_FILE = _PROMPT_DIR / "agy-general-audit-prompt.md"


def _strip_html_comments(text: str) -> str:
    """Remove leading HTML-comment metadata blocks so only the prompt body is sent."""
    return re.sub(r"<!--.*?-->\s*", "", text, flags=re.S).strip()


def _load_prompt_file(path: Path) -> str | None:
    """Return the prompt body from a prompt file, or None if unavailable."""
    try:
        return _strip_html_comments(path.read_text(encoding="utf-8"))
    except OSError:
        return None


@dataclass(frozen=True)
class AgyResult:
    """Fields required from an agy stream-json execution result."""

    conversation_id: str
    response: str
    status: str


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="agy_run.py",
        description=(
            "Unified multi-mode runner and skeptical validator for Antigravity (Gemini 3.7 Flash High).\n"
            "Executes Implementation Plan Documents (IPDs), specification authoring, prompt files, or\n"
            "inline prompts using the Antigravity CLI. Automatically enforces a two-turn verification\n"
            "protocol: Turn 1 executes the task with calibrated engineering diligence, and Turn 2 resumes\n"
            "the exact conversation session to conduct an evidence-backed skeptical audit to eliminate\n"
            "greenwashing, shallow tests, unwired symbols, and unverified completion claims."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""EXECUTION PROTOCOL AND WORKFLOW MODES:

  Turn 1 (Execution):
    Runs the primary task with calibrated diligence preambles (requiring real behavior,
    falsifiable tests with red-then-green proof, path-scoped commits, and zero shallow assertions).

  Turn 2 (Skeptical Audit):
    Resumes the exact conversation session from Turn 1 to conduct an independent-minded audit.
    Requires an explicit evidence table mapping every E-* and V-* item to real test runs,
    falsifiability checks, diff inspections, and honest pass/fail verdicts.

SUPPORTED MODES:
  1. IPD Mode (--ipd <target> | positional ID6 or path):
     Executes a pending Implementation Plan Document (.aw/records/plans/pending/*.ipd.md),
     then performs a skeptical post-execution audit in the same conversation session.
     Example: python3 tools/agy_run.py 7cvh9t
     Example: python3 tools/agy_run.py --ipd .aw/records/plans/executed/20260821-awoptimize-01-nmwy3m-canonical-workflow-schema-and-compiler.ipd.md

  2. Spec Mode (--spec <target> | positional *.spec.md):
     Authors a conformant IPD from a specification document using repository scaffolding tools,
     then performs a completeness and conformance audit in Turn 2.
     Example: python3 tools/agy_run.py --spec .aw/records/specs/superseded/20260809-kso0s4-01-kso0s4-aw-project-layout-storage-wizard-and-state.spec.md

  3. File Mode (--file / -f <path>):
     Executes an external prompt brief file (e.g. under .aw/records/prompts/),
     then verifies task execution in Turn 2.
     Example: python3 tools/agy_run.py --file .aw/records/prompts/untracked/task-brief.md
     Example: python3 tools/agy_run.py -f .aw/records/prompts/pending/my-prompt.prompt.md

  4. Prompt Mode (--prompt "<text>" | positional string):
     Executes an inline prompt string matching `agy -c -p` ergonomics,
     then runs the Turn-2 skeptical verification audit.
     Example: python3 tools/agy_run.py --prompt "refactor installer error handling in engine.py"
     Example: python3 tools/agy_run.py "add unit tests for resolve_target_layout"

AUTONOMOUS EXECUTION AND SANDBOX BOUNDARIES:
  --dangerous, --dangerously-skip-permissions:
     Pass to auto-approve all tool, command, and subagent permission requests without prompting.
     Essential for non-interactive scripting, subagents, and automated orchestration loops.

  --add-dir <DIR>:
     By default, Antigravity restricts file access and command working directories to the repository root.
     Pass --add-dir <DIR> (repeatable) to authorize external directories (e.g. /tmp, sibling repos, caches)
     into the active Antigravity workspace, allowing tools to read, edit, and run commands in those paths.

SESSION CONTINUITY AND ISOLATION:
  - Default: Turn 1 resumes the project's most recent conversation session (--continue).
  - --session-id / -s / -c <ID>: Attaches Turn 1 to a specific conversation ID.
  - --new-session / -n: Forces a fresh, clean-slate session without inheriting prior conversation history.
  - Turn 2 always runs in the exact conversation session returned by Turn 1.

TURN CONTROLS:
  --no-verify, --skip-verify, --no-audit:
     Runs Turn 1 (execution) only without executing the Turn-2 skeptical self-verification audit.
  --verify-only, --audit-only:
     Runs Turn 2 (skeptical verification audit) only on an existing conversation session.

STREAMING LOGS AND MONITORING:
  All raw stream-json events are logged to tmp/antigravity/agy-<pid>-<timestamp>.jsonl.
  Monitor execution in real time from another terminal:
     tail -f tmp/antigravity/agy-<pid>-<timestamp>.jsonl
""",
    )

    # Positional target (optional; auto-detected if mode flags not passed)
    parser.add_argument(
        "target",
        nargs="?",
        help="Target IPD path/id6, spec path, prompt file path, or raw prompt text.",
    )

    # Explicit mode selectors
    mode_group = parser.add_argument_group(
        "Execution Modes (optional if target is auto-detectable)"
    )
    mode_group.add_argument(
        "--ipd",
        dest="ipd_target",
        metavar="IPD",
        help="Execute a pending IPD by path, filename, or 6-char stable ID.",
    )
    mode_group.add_argument(
        "--spec",
        dest="spec_target",
        metavar="SPEC",
        help="Generate a conformant IPD from a specification document.",
    )
    mode_group.add_argument(
        "--file",
        "-f",
        dest="file_target",
        metavar="FILE",
        help="Execute an external prompt file.",
    )
    mode_group.add_argument(
        "--prompt",
        dest="prompt_target",
        metavar="TEXT",
        help="Execute an inline prompt string.",
    )

    # Session management
    session_group = parser.add_argument_group("Session Continuity and Isolation")
    session_group.add_argument(
        "--session-id",
        "--conversation-id",
        "--conversation",
        "-s",
        "-c",
        dest="session_id",
        help=(
            "Existing Antigravity conversation ID to resume. If omitted, uses "
            "ANTIGRAVITY_CONVERSATION_ID if set, otherwise continues the project's "
            "latest conversation."
        ),
    )
    session_group.add_argument(
        "--continue",
        "-C",
        dest="continue_session",
        action="store_true",
        default=True,
        help="Continue the project's most recent conversation (default: True).",
    )
    session_group.add_argument(
        "--new-session",
        "-n",
        dest="new_session",
        action="store_true",
        help="Force a clean-slate session without inheriting prior context.",
    )
    session_group.add_argument(
        "--list-sessions",
        "-l",
        dest="list_sessions",
        action="store_true",
        help="List available Antigravity sessions for this workspace and exit.",
    )

    # Runtime options
    runtime_group = parser.add_argument_group("Runtime and Model Options")
    runtime_group.add_argument(
        "--model",
        dest="model",
        default=None,
        help="Antigravity model ID (default: from ~/.gemini/antigravity-cli/settings.json or agy host default).",
    )
    runtime_group.add_argument(
        "--timeout",
        default="480m",
        help="Maximum timeout for each Antigravity turn (default: 480m).",
    )
    runtime_group.add_argument(
        "--agy",
        dest="agy_executable",
        help="Path to the agy executable (default: find agy on PATH).",
    )
    runtime_group.add_argument(
        "--dangerous",
        "--dangerously-skip-permissions",
        "--dangerously-skip-permission",
        dest="dangerous",
        action="store_true",
        help=(
            "Run agy with --dangerously-skip-permissions for all calls "
            "(auto-approves tool and subagent execution without interactive confirmation prompts)."
        ),
    )
    runtime_group.add_argument(
        "--add-dir",
        dest="add_dirs",
        action="append",
        default=[],
        metavar="DIR",
        help=(
            "Add an external directory outside the repository root into the active Antigravity workspace "
            "(passed to agy --add-dir; repeatable for multiple directories). Extends filesystem and sandbox "
            "boundaries so tools can read, edit, and execute in specified external paths."
        ),
    )

    # Workflow controls
    flow_group = parser.add_argument_group("Validation and Turn Controls")
    flow_group.add_argument(
        "--no-verify",
        "--skip-verify",
        "--no-audit",
        "--skip-audit",
        dest="no_audit",
        action="store_true",
        help=(
            "Execute Turn 1 (task execution) only, skipping the Turn-2 skeptical self-verification audit. "
            "Useful for quick exploratory tasks, single-turn prompts, or when verification is handled independently."
        ),
    )
    flow_group.add_argument(
        "--verify-only",
        "--audit-only",
        dest="audit_only",
        action="store_true",
        help="Execute Turn-2 skeptical audit/verification only on an existing conversation session.",
    )

    return parser


def parse_args(argv: Iterable[str] | None = None) -> argparse.Namespace:
    return build_parser().parse_args(argv)


def repository_root(start: Path) -> Path:
    """Locate the git or workspace root."""
    completed = subprocess.run(
        ["git", "-C", str(start), "rev-parse", "--show-toplevel"],
        check=False,
        capture_output=True,
        text=True,
    )
    if completed.returncode == 0:
        return Path(completed.stdout.strip()).resolve()

    current = start.resolve()
    for candidate in (current, *current.parents):
        if (candidate / ".agents" / "plans").is_dir() or (candidate / ".aw").is_dir():
            return candidate
    raise ScriptError(
        "Run this command from inside a repository with an agent-workflows layout."
    )


def _candidate_plans(root: Path, states: Iterable[str]) -> list[Path]:
    # Backlog mlcbk9 / IPD m734rl: Delegate enumeration to plans_index.plan_files rather
    # than re-implementing a recursive walk. Non-recursion in the previous glob masked
    # the lack of an ignored-path filter; plans_index.plan_files couples the recursive walk,
    # the mandatory ignored-path filter (artifact_core.is_ignored_path), the exclusion
    # of non-plan files (README.md), and legacy root compatibility.
    # We import locally to avoid introducing top-level package imports in agy_run.
    from agent_workflows import plans_index
    from agent_workflows.project_context import project_records_dir

    resolved_root = root.resolve()
    target_states = set(states)
    candidates: list[Path] = []
    rec_plans = project_records_dir(root) / "plans"
    for plans_base in (
        root / ".agents" / "plans",
        rec_plans,
    ):
        if not plans_base.is_dir():
            continue
        for p in plans_index.plan_files(plans_base):
            try:
                rel = p.relative_to(plans_base)
                if rel.parts and rel.parts[0] in target_states:
                    candidates.append(p)
            except ValueError:
                continue

    rec_root = project_records_dir(root).resolve()
    return sorted(
        {
            p.resolve()
            for p in candidates
            if p.resolve().is_relative_to(resolved_root)
            or p.resolve().is_relative_to(rec_root)
        }
    )


def _is_id6(value: str) -> bool:
    from agent_workflows import artifact_core as _core

    return _core.is_valid_artifact_id(value)


def resolve_ipd(root: Path, value: str, states: Iterable[str]) -> Path:
    """Resolve an IPD reference (path, filename, or ID6) within allowed lifecycle states."""
    supplied = Path(value)
    direct = supplied if supplied.is_absolute() else root / supplied
    if direct.is_file():
        resolved = direct.resolve()
        from agent_workflows.project_context import project_records_dir

        # Verify it is under a plans directory
        plans_roots = [
            (root / ".agents" / "plans").resolve(),
            (project_records_dir(root) / "plans").resolve(),
        ]
        matched_state = False
        for pr in plans_roots:
            try:
                rel = resolved.relative_to(pr)
                if rel.parts and rel.parts[0] in states:
                    matched_state = True
                    break
            except ValueError:
                continue
        if not matched_state:
            state_text = ", ".join(states)
            raise ScriptError(
                f"IPD {resolved} is not in an allowed plan state: {state_text}."
            )
        return resolved

    # Backlog mlcbk9: Matching branches, error messages, and direct.is_file()
    # are preserved unchanged. Ambiguity rendering uses root.resolve().
    from agent_workflows import artifact_core as _core

    candidates = _candidate_plans(root, states)
    if value.endswith(".md") or "/" in value or "\\" in value:
        matches = [p for p in candidates if p.name == supplied.name]
    else:
        norm_id = _core.normalize_artifact_id_lookup(value)
        if norm_id is not None:
            matches = [p for p in candidates if f"-{norm_id}-" in p.name]
        else:
            matches = [p for p in candidates if p.name == value]

    if not matches:
        state_text = ", ".join(states)
        raise ScriptError(
            f"No IPD matching {value!r} found in plan states: {state_text}."
        )
    if len(matches) > 1:
        rendered = "\n".join(
            f"  - {_core.repo_relative_posix(p, root)}" for p in matches
        )
        raise ScriptError(f"IPD reference {value!r} is ambiguous:\n{rendered}")
    return matches[0].resolve()


def resolve_spec(root: Path, value: str) -> Path:
    """Resolve a specification document path."""
    supplied = Path(value)
    direct = supplied if supplied.is_absolute() else root / supplied
    if direct.is_file():
        return direct.resolve()

    # Backlog 8jl0rx / IPD a6ootg: Delegate enumeration to specs._spec_files rather
    # than re-implementing a recursive walk. Non-recursion in the previous glob masked
    # the lack of an ignored-path filter; specs._spec_files couples the recursive walk,
    # the mandatory ignored-path filter (artifact_core.is_ignored_path), the exclusion
    # of non-spec files (README.md), and legacy root compatibility.
    # We import locally to avoid introducing top-level package imports in agy_run.
    from agent_workflows import specs

    # specs._spec_files may return out-of-repo paths under non-repository backends;
    # downstream consumers (relative_posix, Turn-1 prompt) require in-repo paths.
    # Normalize and fence candidates to the repository root.
    resolved_root = root.resolve()
    candidates = sorted(
        {
            p.resolve()
            for p in specs._spec_files(root)
            if p.resolve().is_relative_to(resolved_root)
        }
    )

    from agent_workflows import artifact_core as _core

    norm_id = _core.normalize_artifact_id_lookup(value)
    if norm_id is not None:
        matches = [
            p
            for p in candidates
            if p.name == supplied.name or f"-{norm_id}-" in p.name or value in p.name
        ]
    else:
        matches = [p for p in candidates if p.name == supplied.name or value in p.name]
    if not matches:
        raise ScriptError(f"No specification matching {value!r} found.")
    if len(matches) > 1:
        rendered = "\n".join(f"  - {p.relative_to(resolved_root)}" for p in matches)
        raise ScriptError(
            f"Specification reference {value!r} is ambiguous:\n{rendered}"
        )
    return matches[0].resolve()


def resolve_prompt_file(root: Path, value: str) -> Path:
    """Resolve an external prompt brief file."""
    supplied = Path(value)
    direct = supplied if supplied.is_absolute() else root / supplied
    if direct.is_file():
        return direct.resolve()
    raise ScriptError(f"Prompt file not found: {value}")


def stable_id_from_filename(path: Path) -> str:
    from agent_workflows import artifact_naming as _naming

    parts = _naming.identity_parts(path.name)
    if parts is None:
        raise ScriptError(f"Cannot determine artifact ID from {path.name}.")
    return parts[3]


def relative_posix(root: Path, path: Path) -> str:
    return path.resolve().relative_to(root.resolve()).as_posix()


def resolve_agy(explicit_path: str | None) -> str:
    """Return an executable agy path or raise an actionable error."""
    if explicit_path:
        candidate = Path(explicit_path).expanduser()
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate.resolve())
        raise ScriptError(f"The --agy path is not executable: {candidate}")

    discovered = shutil.which("agy")
    if discovered:
        return discovered
    raise ScriptError(
        "Cannot find 'agy' on PATH. Install Antigravity CLI or pass --agy PATH."
    )


def _compact(value: object, limit: int = 180) -> str:
    text = " ".join(str(value).split())
    if len(text) <= limit:
        return text
    return f"{text[: limit - 3]}..."


def _is_test_command(command: str) -> bool:
    return (
        re.search(
            r"(?:^|\s)(?:pytest|py\.test|unittest|tox|nox|cargo\s+test|"
            r"go\s+test|npm\s+(?:run\s+)?test|pnpm\s+(?:run\s+)?test|"
            r"yarn\s+(?:run\s+)?test)(?:\s|$)",
            command,
            flags=re.I,
        )
        is not None
    )


def _progress_messages(event: dict[str, object], phase: str) -> list[tuple[str, str]]:
    event_type = str(event.get("event", ""))
    if event_type == "init":
        return [("init", f"[{phase}] Antigravity initialized")]

    if event_type == "result":
        result = event.get("result")
        status = (
            str(result.get("status", "UNKNOWN"))
            if isinstance(result, dict)
            else "UNKNOWN"
        )
        return [(f"result:{status}", f"[{phase}] completed: {status}")]

    if event_type != "step_update":
        return []
    step = event.get("step_update")
    if not isinstance(step, dict):
        return []

    step_index = str(step.get("step_index", "?"))
    state = str(step.get("state", "")).upper()
    state_word = {
        "ACTIVE": "started",
        "DONE": "finished",
        "ERROR": "failed",
        "CANCELED": "canceled",
    }.get(state, state.lower() or "updated")
    messages: list[tuple[str, str]] = []

    tool = step.get("tool_info")
    if isinstance(tool, dict):
        name = _compact(agy_tool_name(step) or "tool", 60)
        parameters = tool.get("parameters")
        command = ""
        if isinstance(parameters, dict):
            candidate = parameters.get("command", parameters.get("cmd", ""))
            if isinstance(candidate, list):
                command = " ".join(str(part) for part in candidate)
            else:
                command = str(candidate)
        if command:
            kind = "tests" if _is_test_command(command) else "command"
            message = f"[{phase}] {kind} {state_word}: {_compact(command)}"
        else:
            message = f"[{phase}] tool {state_word}: {name}"
        messages.append((f"step:{step_index}:{state}:tool:{name}", message))

    subagent = step.get("subagent_info")
    if isinstance(subagent, dict):
        subagents = subagent.get("subagents")
        count = len(subagents) if isinstance(subagents, list) else 1
        noun = "subagent" if count == 1 else "subagents"
        messages.append(
            (
                f"step:{step_index}:{state}:subagents:{count}",
                f"[{phase}] {count} {noun} {state_word}",
            )
        )

    step_type = str(step.get("step_type", ""))
    if not messages and step_type == "agent_response" and state == "DONE":
        messages.append(
            (
                f"step:{step_index}:agent-response",
                f"[{phase}] agent response finished",
            )
        )
    return messages


_SANDBOXED_WRITE_REJECTION_RE = re.compile(
    r"(?:declaring permissions:\s*)?cortex tool write_to_file:.*?"
    r"(\S+)\s+is not a valid artifact path;\s*artifacts must be in\s+(\S+)"
)


def _is_sandboxed_repo_write_rejection(error: str, root: Path) -> Path | None:
    """Return the rejected repository path if `error` is a benign sandboxed write_to_file rejection.

    Antigravity sandboxes `write_to_file` to its internal brain directory and rejects paths
    targeting the active workspace / repository. When the agent writes the file via `run_command`
    and also attempts `write_to_file`, Antigravity reports a terminal ERROR even though the run
    succeeded and the intended file exists on disk.

    To be classified as benign:
    1. The error string must match the exact Antigravity artifact path rejection payload.
    2. The rejected path must be within the target repository workspace.
    3. The file must exist on disk (proving the write landed, e.g. via `run_command`).
    """
    if not error:
        return None
    match = _SANDBOXED_WRITE_REJECTION_RE.search(error)
    if not match:
        return None
    raw_path_str = match.group(1).strip()
    raw_path = Path(raw_path_str)
    root_resolved = root.resolve()
    target_path = raw_path if raw_path.is_absolute() else (root / raw_path)
    try:
        target_resolved = target_path.resolve()
    except (OSError, RuntimeError):
        return None

    try:
        target_resolved.relative_to(root_resolved)
    except ValueError:
        # Path is outside the repository root; genuine failure, do not downgrade
        return None

    if not target_resolved.exists():
        # File was not actually created or written; genuine failure, do not downgrade
        return None

    return target_resolved


def run_agy(
    *,
    executable: str,
    root: Path,
    prompt: str,
    phase: str,
    session_id: str | None,
    use_continue: bool,
    timeout: str,
    skip_permissions: bool,
    add_dirs: list[str] | None = None,
    model: str | None = None,
) -> AgyResult:
    """Run one headless Antigravity turn, persist its stream, and validate output."""
    command = [
        executable,
        "-p",
        prompt,
        "--output-format",
        "stream-json",
        "--print-timeout",
        timeout,
    ]
    if model:
        command.extend(("--model", model))
    if session_id:
        command.extend(("--conversation", session_id))
    elif use_continue:
        command.append("--continue")
    if skip_permissions:
        command.append("--dangerously-skip-permissions")
    if add_dirs:
        for d in add_dirs:
            command.extend(("--add-dir", str(d)))

    log_directory = root / "tmp" / "antigravity"
    log_directory.mkdir(parents=True, exist_ok=True)
    log_path = log_directory / f"agy-{os.getpid()}-{time.time_ns()}.jsonl"
    print(
        f"[{phase}] Antigravity turn started. Event stream logged to:",
        file=sys.stderr,
        flush=True,
    )
    print(f"  tail -f {log_path}", file=sys.stderr, flush=True)

    child_env = dict(os.environ)
    child_env["AW_NONINTERACTIVE"] = "1"
    process = subprocess.Popen(
        command,
        cwd=root,
        env=child_env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        text=True,
        bufsize=1,
    )
    if process.stdout is None:
        process.kill()
        raise ScriptError("Antigravity stdout stream was not available.")

    payload: dict[str, object] | None = None
    reported: set[str] = set()
    with log_path.open("w", encoding="utf-8") as stream:
        for line in process.stdout:
            stream.write(line)
            stream.flush()
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(event, dict):
                continue
            for key, message in _progress_messages(event, phase):
                if key not in reported:
                    print(message, file=sys.stderr, flush=True)
                    reported.add(key)
            if event.get("event") == "result" and isinstance(event.get("result"), dict):
                payload = event["result"]

    returncode = process.wait()
    if payload is None:
        raise ScriptError(
            f"Antigravity emitted no terminal result event (exit {returncode}); inspect {log_path}."
        )

    status = str(payload.get("status", ""))
    error = str(payload.get("error", "")).strip()

    if returncode == 0 and status != "SUCCESS":
        rejected_file = _is_sandboxed_repo_write_rejection(error, root)
        if rejected_file is not None:
            try:
                rel = rejected_file.relative_to(root.resolve()).as_posix()
            except ValueError:
                rel = rejected_file.as_posix()
            print(
                f"[{phase}] Warning: downgraded benign sandboxed write_to_file rejection on repo path "
                f"'{rel}' to SUCCESS (file exists on disk via run_command).",
                file=sys.stderr,
                flush=True,
            )
            status = "SUCCESS"

    if returncode != 0 or status != "SUCCESS":
        detail = error or f"inspect {log_path}"
        raise ScriptError(
            f"Antigravity ended with status {status or 'UNKNOWN'} (exit {returncode}): {detail}"
        )

    conversation_id = str(payload.get("conversation_id", "")).strip()
    if not conversation_id:
        raise ScriptError("Antigravity succeeded but returned no conversation_id.")
    return AgyResult(
        conversation_id=conversation_id,
        response=str(payload.get("response", "")),
        status=status,
    )


def build_turn1_prompt(mode: str, target: str) -> str:
    """Build the calibrated Turn-1 prompt for the selected mode."""
    if mode == "ipd":
        preamble = _load_prompt_file(_IPD_EXECUTION_PREAMBLE_FILE)
        instruction = f"read and execute `{target}`"
        return f"{preamble}\n\n{instruction}" if preamble else instruction
    elif mode == "spec":
        preamble = _load_prompt_file(_SPEC_PREAMBLE_FILE)
        instruction = (
            f"Author a conformant Implementation Plan Document (IPD) from specification `{target}`. "
            f"Use `aw ipd scaffold`, assign IDs with `aw ipd sync`, and verify with `aw ipd lint`."
        )
        return f"{preamble}\n\n{instruction}" if preamble else instruction
    elif mode == "file":
        preamble = _load_prompt_file(_GENERAL_PREAMBLE_FILE)
        instruction = f"read and execute `{target}`"
        return f"{preamble}\n\n{instruction}" if preamble else instruction
    else:  # prompt
        preamble = _load_prompt_file(_GENERAL_PREAMBLE_FILE)
        return f"{preamble}\n\n{target}" if preamble else target


def build_turn2_prompt(mode: str, target: str, extra: str = "") -> str:
    """Build the calibrated Turn-2 skeptical audit prompt for the selected mode."""
    if mode == "ipd":
        durable = _load_prompt_file(_IPD_SELF_AUDIT_PROMPT_FILE)
        if durable is not None:
            return durable.replace("{IPD_PATH}", target)
        return f"Perform a skeptical post-execution audit of executed IPD: `{target}`."
    elif mode == "spec":
        durable = _load_prompt_file(_SPEC_AUDIT_PROMPT_FILE)
        if durable is not None:
            prompt = durable.replace("{IPD_PATH}", target)
            return prompt.replace("{SPEC_PATH}", extra)
        return f"Perform a skeptical completeness audit of IPD `{target}` against spec `{extra}`."
    else:  # file or prompt
        durable = _load_prompt_file(_GENERAL_AUDIT_PROMPT_FILE)
        if durable is not None:
            return durable
        return "Perform a skeptical verification of the task completed in this session."


def resolve_mode_and_target(
    root: Path, args: argparse.Namespace
) -> tuple[str, str, str]:
    """Determine the active mode, resolved target, and secondary metadata."""
    if args.ipd_target:
        ipd_path = resolve_ipd(
            root,
            args.ipd_target,
            ("pending", "executed" if args.audit_only else "pending"),
        )
        return "ipd", relative_posix(root, ipd_path), ""
    if args.spec_target:
        spec_path = resolve_spec(root, args.spec_target)
        return "spec", relative_posix(root, spec_path), ""
    if args.file_target:
        file_path = resolve_prompt_file(root, args.file_target)
        return "file", relative_posix(root, file_path), ""
    if args.prompt_target:
        return "prompt", args.prompt_target, ""

    # Auto-detection from positional target
    if not args.target:
        raise ScriptError("No target specified. Pass an IPD, spec, file, or prompt.")

    target_str = args.target.strip()
    target_path = Path(target_str)
    direct = target_path if target_path.is_absolute() else root / target_path

    if direct.is_file():
        if target_str.endswith(".spec.md"):
            return "spec", relative_posix(root, direct), ""
        if (
            ".agents/plans" in direct.as_posix()
            or ".aw/records/plans" in direct.as_posix()
        ):
            return "ipd", relative_posix(root, direct), ""
        return "file", relative_posix(root, direct), ""

    # Try IPD resolution by ID or pending name
    try:
        ipd_path = resolve_ipd(
            root, target_str, ("pending", "executed" if args.audit_only else "pending")
        )
        return "ipd", relative_posix(root, ipd_path), ""
    except ScriptError:
        pass

    # Try spec resolution
    try:
        spec_path = resolve_spec(root, target_str)
        return "spec", relative_posix(root, spec_path), ""
    except ScriptError:
        pass

    # Fallback: treat positional string as inline prompt
    return "prompt", target_str, ""


def main(argv: Iterable[str] | None = None) -> int:
    try:
        return run(argv)
    except KeyboardInterrupt:
        print("Interrupted.", file=sys.stderr)
        return 130
    except ScriptError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


def run(argv: Iterable[str] | None = None) -> int:
    args = parse_args(argv)
    root = repository_root(Path.cwd())

    if args.list_sessions:
        from agent_workflows import agy_sessions

        return agy_sessions.main([str(root)])

    executable = resolve_agy(args.agy_executable)
    mode, target_rel, extra = resolve_mode_and_target(root, args)

    # Session setup
    initial_session = args.session_id or os.environ.get("ANTIGRAVITY_CONVERSATION_ID")
    use_continue = (
        False if args.new_session else (True if not initial_session else False)
    )

    execution_session_id = initial_session

    if not args.audit_only:
        print(
            f"Executing [{mode} mode] {target_rel} in Antigravity...",
            file=sys.stderr,
            flush=True,
        )
        turn1_prompt = build_turn1_prompt(mode, target_rel)
        execution = run_agy(
            executable=executable,
            root=root,
            prompt=turn1_prompt,
            phase="execution",
            session_id=initial_session,
            use_continue=use_continue,
            timeout=args.timeout,
            skip_permissions=args.dangerous,
            add_dirs=args.add_dirs,
            model=args.model,
        )
        print("\n=== Antigravity Execution Report ===\n")
        print(execution.response.rstrip())
        execution_session_id = execution.conversation_id

    if args.no_audit:
        return 0

    # Prepare audited target for Turn 2
    audited_target = target_rel
    audit_extra = extra
    if mode == "ipd":
        # Resolve executed copy if moved during turn 1
        plan_id = stable_id_from_filename(root / target_rel)
        try:
            audited = resolve_ipd(root, plan_id, ("executed",))
        except ScriptError:
            audited = resolve_ipd(root, plan_id, ("pending",))
        audited_target = relative_posix(root, audited)
    elif mode == "spec":
        audit_extra = target_rel

    print(
        f"\nAuditing [{mode} mode] in the same session...", file=sys.stderr, flush=True
    )
    turn2_prompt = build_turn2_prompt(mode, audited_target, audit_extra)
    audit = run_agy(
        executable=executable,
        root=root,
        prompt=turn2_prompt,
        phase="audit",
        session_id=execution_session_id,
        use_continue=False,  # Always use exact conversation ID for turn 2
        timeout=args.timeout,
        skip_permissions=args.dangerous,
        add_dirs=args.add_dirs,
        model=args.model,
    )
    print("\n=== Antigravity Skeptical Audit Report ===\n")
    print(audit.response.rstrip())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
