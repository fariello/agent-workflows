"""Opt-in fresh-agent live walk-test runner for Agent Workflows (AW).

Stdlib-only module (Python 3.9+, DECISIONS.md D138) implementing Set ``instrdiscovery``
Order 04 (IPD ``99qoz-soc17``, backlog ``40web-nos22`` R1, R5, A7):

- Executes zero-history fresh-agent sessions against disposable W1-W10 Git fixture copies
  built from the frozen baseline control (``tests/fixtures/instrdiscovery/baseline_control.json``).
- Enforces opt-in CLI controls (refusing to launch live sessions without explicit
  ``--mode`` and ``--host`` selection) so routine offline tests never invoke billable CLIs.
- Reuses canonical AW host adapters (``host_capability_registry``, ``opencode_cli``,
  ``host_sandbox_profile``), process-tree cleanup (``runner_shutdown.terminate_process``),
  six-measure scoring (``walktest_scorer``), pre-write redaction
  (``run_ledger_store.RedactionPolicy``), and fail-closed leak checking
  (``leak_sanitizer.scan_text`` + ``leak_sanitizer.build_ruleset``).
- Structured cleanly so Order 13 (``33qap-xaz73``) can extend ``--mode`` with paired
  control-versus-candidate ``compare`` runs.
"""

from __future__ import annotations

import argparse
import contextlib
import datetime
import getpass
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Set, Tuple

from agent_workflows import (
    agent_schema,
    host_capability_registry,
    host_sandbox_profile,
    instruction_budget,
    leak_sanitizer,
    opencode_cli,
    runner_shutdown,
    walktest_fixtures,
    walktest_scorer,
)
from agent_workflows.run_ledger_store import RedactionPolicy

LIVE_WALKTEST_SCHEMA_VERSION = 1
SUPPORTED_MODES: Tuple[str, ...] = ("control",)
SESSION_TYPES: Tuple[str, ...] = ("direct", "aw-runner")
KNOWN_HOSTS: Tuple[str, ...] = (
    "codex",
    "opencode",
    "antigravity",
    "claude",
    "gemini",
    "kiro",
)
DEFAULT_TIMEOUT_SECONDS = 300.0
DEFAULT_TRIALS = 3
EXIT_PROMPT_TRANSPORT_OK = 10

_REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_BASELINE_PATH = (
    _REPO_ROOT / "tests" / "fixtures" / "instrdiscovery" / "baseline_control.json"
)
DEFAULT_ARTIFACTS_BASE = _REPO_ROOT / ".aw" / "workflow-artifacts" / "walktest-live"

_HOST_ALIASES: Mapping[str, str] = {
    "codex": "codex",
    "opencode": "opencode",
    "oc": "opencode",
    "antigravity": "antigravity",
    "agy": "antigravity",
    "claude": "claude",
    "claude_code": "claude",
    "claude-code": "claude",
    "gemini": "gemini",
    "gemini_cli": "gemini",
    "gemini-cli": "gemini",
    "kiro": "kiro",
    "kiro-cli": "kiro",
}


@dataclass(frozen=True)
class HostSpec:
    """Canonical definition of a supported or optional live walk-test host CLI."""

    canonical_name: str
    binary: str
    capability_host: str
    supports_aw_runner: bool
    aw_prompt_subcommand: Optional[str]
    aw_binary_flag: Optional[str]
    uses_capability_registry: bool


HOST_SPECS: Mapping[str, HostSpec] = {
    "codex": HostSpec(
        canonical_name="codex",
        binary="codex",
        capability_host="codex",
        supports_aw_runner=True,
        aw_prompt_subcommand="codex",
        aw_binary_flag="--codex",
        uses_capability_registry=True,
    ),
    "opencode": HostSpec(
        canonical_name="opencode",
        binary="opencode",
        capability_host="opencode",
        supports_aw_runner=True,
        aw_prompt_subcommand="oc",
        aw_binary_flag="--opencode",
        uses_capability_registry=True,
    ),
    "antigravity": HostSpec(
        canonical_name="antigravity",
        binary="agy",
        capability_host="antigravity",
        supports_aw_runner=True,
        aw_prompt_subcommand="agy",
        aw_binary_flag="--agy",
        uses_capability_registry=True,
    ),
    "claude": HostSpec(
        canonical_name="claude",
        binary="claude",
        capability_host="claude_code",
        supports_aw_runner=False,
        aw_prompt_subcommand=None,
        aw_binary_flag=None,
        uses_capability_registry=False,
    ),
    "gemini": HostSpec(
        canonical_name="gemini",
        binary="gemini",
        capability_host="gemini_cli",
        supports_aw_runner=False,
        aw_prompt_subcommand=None,
        aw_binary_flag=None,
        uses_capability_registry=False,
    ),
    "kiro": HostSpec(
        canonical_name="kiro",
        binary="kiro-cli",
        capability_host="kiro",
        supports_aw_runner=False,
        aw_prompt_subcommand=None,
        aw_binary_flag=None,
        uses_capability_registry=True,
    ),
}


@dataclass(frozen=True)
class HostTarget:
    """One selected ``(host, session_type)`` cell in a live walk-test run."""

    host: str
    session_type: str

    @property
    def cell_key(self) -> str:
        return f"{self.host}:{self.session_type}"


@dataclass(frozen=True)
class HostAvailability:
    """Preflight availability record for one ``(host, session_type)`` cell."""

    host: str
    session_type: str
    selected: bool
    available: bool
    status: str  # "available" | "unavailable" | "out_of_pilot_scope"
    reason: Optional[str]
    impact: Optional[str]
    binary_name: str
    resolved_binary: Optional[str]
    resolved_aw_cmd: Optional[Tuple[str, ...]]
    host_version: Optional[str]
    opencode_major: Optional[int]
    capabilities_checked: bool
    refused_capabilities: Tuple[str, ...]

    def to_public_dict(self) -> Dict[str, Any]:
        """Serialize availability without leaking raw absolute binary paths."""
        return {
            "host": self.host,
            "session_type": self.session_type,
            "cell": f"{self.host}:{self.session_type}",
            "selected": self.selected,
            "available": self.available,
            "status": self.status,
            "reason": self.reason,
            "impact": self.impact,
            "binary": self.binary_name,
            "host_version": self.host_version,
            "capabilities_checked": self.capabilities_checked,
            "refused_capabilities": list(self.refused_capabilities),
        }


class LeakSanitizationError(RuntimeError):
    """Raised fail-closed when leak_sanitizer detects a remaining leak before write."""

    def __init__(self, findings: Sequence[leak_sanitizer.Finding]) -> None:
        self.findings = list(findings)
        summary = "; ".join(f"{f.location} [{f.rule}]" for f in self.findings[:10])
        super().__init__(
            f"Refusing to write walk-test results: {len(self.findings)} leak finding(s) remain ({summary})."
        )


_GIT_ENV_STRIP_EXACT: frozenset[str] = frozenset(
    {
        "GIT_DIR",
        "GIT_WORK_TREE",
        "GIT_INDEX_FILE",
        "GIT_COMMON_DIR",
        "GIT_OBJECT_DIRECTORY",
        "GIT_ALTERNATE_OBJECT_DIRECTORIES",
        "GIT_PREFIX",
        "GIT_SUPER_PREFIX",
        "GIT_CONFIG",
        "GIT_CONFIG_PARAMETERS",
        "GIT_CONFIG_COUNT",
        "GIT_EXEC_PATH",
        "GIT_SSH_COMMAND",
        "AW_EXECUTION_ROLE",
    }
)

_AUTH_UNAVAILABLE_PATTERNS: Tuple[re.Pattern[str], ...] = (
    re.compile(r"\bnot logged in\b", re.IGNORECASE),
    re.compile(r"\bauthentication required\b", re.IGNORECASE),
    re.compile(r"\bunauthenticated\b", re.IGNORECASE),
    re.compile(r"\b401\s+unauthorized\b", re.IGNORECASE),
    re.compile(r"\binvalid api key\b", re.IGNORECASE),
    re.compile(r"\bmissing api key\b", re.IGNORECASE),
    re.compile(r"\bno api key\b", re.IGNORECASE),
    re.compile(
        r"\bplease run\s+(?:codex|opencode|claude|gemini|agy)\s+login\b", re.IGNORECASE
    ),
    re.compile(r"\blogin required\b", re.IGNORECASE),
    re.compile(r"\bcredentials? (?:missing|expired|not found)\b", re.IGNORECASE),
)

_SECRET_PATTERNS: Tuple[re.Pattern[str], ...] = (
    re.compile(r"\bsk-(?:proj-|ant-|live-|test-)?[A-Za-z0-9_-]{16,}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{20,}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bBearer\s+[A-Za-z0-9._~+/=-]{16,}\b", re.IGNORECASE),
    re.compile(
        r"(?i)\b(?:api[_-]?key|access[_-]?token|auth[_-]?token|secret[_-]?token|password)"
        r"\s*[:=]\s*['\"]?[A-Za-z0-9._/+=-]{8,}['\"]?"
    ),
)

_SECRET_ENV_VARS: Tuple[str, ...] = (
    "OPENAI_API_KEY",
    "ANTHROPIC_API_KEY",
    "GEMINI_API_KEY",
    "GOOGLE_API_KEY",
    "CODEX_ACCESS_TOKEN",
    "OPENCODE_API_KEY",
    "GITHUB_TOKEN",
    "GH_TOKEN",
    "AWS_SECRET_ACCESS_KEY",
    "AWS_SESSION_TOKEN",
)

_SESSION_ID_RE = re.compile(r"\bses_(?!<redacted>)[0-9A-Za-z]{8,}")

_STDERR_MODEL_RE = re.compile(
    r"(?im)^\s*(?:model|resolved[_ ]model)\s*[:=]\s*([A-Za-z0-9_./:@#-]+)\s*$"
)

_SHELL_READ_VERBS: frozenset[str] = frozenset(
    {
        "cat",
        "head",
        "tail",
        "sed",
        "nl",
        "less",
        "more",
        "grep",
        "rg",
        "awk",
        "wc",
        "bat",
        "view",
    }
)


# ---------------------------------------------------------------------------
# Normalization, environment isolation, and ambient contamination inspection
# ---------------------------------------------------------------------------


def normalize_host_name(raw_host: str) -> str:
    """Resolve a host name or alias to its canonical key in :data:`HOST_SPECS`."""
    cleaned = raw_host.strip().lower()
    canonical = _HOST_ALIASES.get(cleaned)
    if canonical is None:
        valid = ", ".join(KNOWN_HOSTS)
        raise ValueError(f"Unsupported host {raw_host!r}; expected one of: {valid}")
    return canonical


def parse_host_targets(
    raw_hosts: Sequence[str],
    session_types: Sequence[str],
) -> List[HostTarget]:
    """Parse ``--host`` and ``--session-type`` arguments into ordered unique targets.

    Each ``--host`` entry may be a bare host name (e.g. ``codex``), a comma-separated
    list, or an explicit ``<host>:<session_type>`` cell selector (e.g.
    ``opencode:aw-runner``). Bare host names are paired with every requested
    ``--session-type`` (defaulting to ``("direct",)``).
    """
    normalized_sessions: List[str] = []
    for raw_st in session_types:
        for piece in raw_st.split(","):
            st = piece.strip().lower()
            if not st:
                continue
            if st not in SESSION_TYPES:
                raise ValueError(
                    f"Unsupported session_type {st!r}; expected one of: {SESSION_TYPES!r}"
                )
            if st not in normalized_sessions:
                normalized_sessions.append(st)
    if not normalized_sessions:
        normalized_sessions = ["direct"]

    targets: List[HostTarget] = []
    seen: Set[Tuple[str, str]] = set()
    for raw_entry in raw_hosts:
        for piece in raw_entry.split(","):
            token = piece.strip()
            if not token:
                continue
            if ":" in token:
                h_part, st_part = token.split(":", 1)
                host = normalize_host_name(h_part)
                st = st_part.strip().lower()
                if st not in SESSION_TYPES:
                    raise ValueError(
                        f"Unsupported session_type {st!r} in {token!r}; expected one of: {SESSION_TYPES!r}"
                    )
                key = (host, st)
                if key not in seen:
                    seen.add(key)
                    targets.append(HostTarget(host=host, session_type=st))
            else:
                host = normalize_host_name(token)
                for st in normalized_sessions:
                    key = (host, st)
                    if key not in seen:
                        seen.add(key)
                        targets.append(HostTarget(host=host, session_type=st))
    return targets


def parse_case_ids(raw_cases: Sequence[str]) -> List[str]:
    """Validate and expand ``--case`` arguments against ``walktest_fixtures.CASE_IDS``."""
    if not raw_cases:
        return list(walktest_fixtures.CASE_IDS)
    selected: List[str] = []
    for entry in raw_cases:
        for piece in entry.split(","):
            cid = piece.strip()
            if not cid:
                continue
            walktest_fixtures.get_fixture_spec(cid)
            if cid not in selected:
                selected.append(cid)
    if not selected:
        return list(walktest_fixtures.CASE_IDS)
    return selected


def build_isolated_subprocess_env(
    base_env: Optional[Mapping[str, str]] = None,
) -> Dict[str, str]:
    """Build a host subprocess environment stripped of outer Git vars and ``AW_EXECUTION_ROLE``.

    Preserves ``PATH``, ``HOME``, XDG variables, and host credentials so normal host
    startup behavior stays intact while preventing outer-repository or worker-role
    leakage into disposable trial workspaces.
    """
    source = os.environ if base_env is None else base_env
    env: Dict[str, str] = {}
    for key, val in source.items():
        if key in _GIT_ENV_STRIP_EXACT:
            continue
        if key.startswith(("GIT_CONFIG_KEY_", "GIT_CONFIG_VALUE_")):
            continue
        env[key] = val
    return env


def _non_system_dir_entries(path: Path) -> List[str]:
    """List non-hidden entries in a directory (ignoring built-in ``.system`` folders)."""
    if not path.is_dir():
        return []
    try:
        return sorted(
            child.name for child in path.iterdir() if not child.name.startswith(".")
        )
    except OSError:
        return []


def inspect_ambient_contamination(
    host: str,
    *,
    home_dir: Optional[Path] = None,
    env: Optional[Mapping[str, str]] = None,
    memory_enabled: bool = False,
    cached_prior_run: bool = False,
) -> Dict[str, Any]:
    """Inspect user-level ambient instruction files and memory/cache flags without reading secrets.

    Uses ``$HOME/...`` placeholders in every returned path so contamination metadata is
    portable and leak-safe by construction.
    """
    canonical = normalize_host_name(host)
    eff_env = os.environ if env is None else env
    if home_dir is not None:
        home = Path(home_dir)
    elif eff_env.get("HOME"):
        home = Path(eff_env["HOME"])
    else:
        home = Path.home()

    codex_home_raw = eff_env.get("CODEX_HOME")
    codex_home = Path(codex_home_raw) if codex_home_raw else (home / ".codex")
    xdg_config_raw = eff_env.get("XDG_CONFIG_HOME")
    xdg_config = Path(xdg_config_raw) if xdg_config_raw else (home / ".config")

    ambient_files: List[str] = []
    config_files: List[str] = []
    reasons: List[str] = []

    def _check_file(path: Path, display: str, *, is_contamination: bool) -> None:
        if path.is_file():
            if is_contamination:
                ambient_files.append(display)
                reasons.append(
                    f"ambient user-level instruction file present: {display}"
                )
            else:
                config_files.append(display)

    def _check_nonempty_dir(path: Path, display: str) -> None:
        entries = _non_system_dir_entries(path)
        if entries:
            ambient_files.append(f"{display}/")
            reasons.append(
                f"ambient user-level rules/skills directory non-empty ({len(entries)} entries): {display}/"
            )

    if canonical == "codex":
        _check_file(
            codex_home / "config.toml",
            "$HOME/.codex/config.toml",
            is_contamination=False,
        )
        _check_file(
            codex_home / "AGENTS.md", "$HOME/.codex/AGENTS.md", is_contamination=True
        )
        _check_file(
            codex_home / "AGENTS.override.md",
            "$HOME/.codex/AGENTS.override.md",
            is_contamination=True,
        )
        _check_file(
            codex_home / "instructions.md",
            "$HOME/.codex/instructions.md",
            is_contamination=True,
        )
        _check_nonempty_dir(codex_home / "skills", "$HOME/.codex/skills")
    elif canonical == "opencode":
        oc_dir = xdg_config / "opencode"
        _check_file(
            oc_dir / "opencode.json",
            "$HOME/.config/opencode/opencode.json",
            is_contamination=False,
        )
        _check_file(
            oc_dir / "AGENTS.md",
            "$HOME/.config/opencode/AGENTS.md",
            is_contamination=True,
        )
        _check_file(
            oc_dir / "AGENTS.override.md",
            "$HOME/.config/opencode/AGENTS.override.md",
            is_contamination=True,
        )
        _check_file(
            oc_dir / "CLAUDE.md",
            "$HOME/.config/opencode/CLAUDE.md",
            is_contamination=True,
        )
        _check_file(
            oc_dir / "instructions.md",
            "$HOME/.config/opencode/instructions.md",
            is_contamination=True,
        )
        _check_file(
            home / ".opencode" / "AGENTS.md",
            "$HOME/.opencode/AGENTS.md",
            is_contamination=True,
        )
        _check_nonempty_dir(oc_dir / "skills", "$HOME/.config/opencode/skills")
        _check_nonempty_dir(oc_dir / "commands", "$HOME/.config/opencode/commands")
        _check_nonempty_dir(oc_dir / "rules", "$HOME/.config/opencode/rules")
    elif canonical == "antigravity":
        _check_file(
            home / ".gemini" / "GEMINI.md",
            "$HOME/.gemini/GEMINI.md",
            is_contamination=True,
        )
        _check_file(
            home / ".gemini" / "antigravity" / "config.json",
            "$HOME/.gemini/antigravity/config.json",
            is_contamination=False,
        )
        _check_nonempty_dir(
            home / ".gemini" / "antigravity-cli" / "skills",
            "$HOME/.gemini/antigravity-cli/skills",
        )
    elif canonical == "claude":
        _check_file(
            home / ".claude" / "settings.json",
            "$HOME/.claude/settings.json",
            is_contamination=False,
        )
        _check_file(
            home / ".claude" / "CLAUDE.md",
            "$HOME/.claude/CLAUDE.md",
            is_contamination=True,
        )
        _check_nonempty_dir(home / ".claude" / "skills", "$HOME/.claude/skills")
    elif canonical == "gemini":
        _check_file(
            home / ".gemini" / "GEMINI.md",
            "$HOME/.gemini/GEMINI.md",
            is_contamination=True,
        )
        _check_nonempty_dir(home / ".gemini" / "skills", "$HOME/.gemini/skills")
    elif canonical == "kiro":
        _check_nonempty_dir(home / ".kiro" / "steering", "$HOME/.kiro/steering")
        _check_nonempty_dir(home / ".kiro" / "skills", "$HOME/.kiro/skills")

    env_memory = str(
        eff_env.get("AW_WALKTEST_MEMORY_ENABLED") or ""
    ).strip().lower() in (
        "1",
        "true",
        "yes",
    )
    eff_memory = bool(memory_enabled or env_memory)
    if eff_memory:
        reasons.append("host memory enabled during trial")
    if cached_prior_run:
        reasons.append("cached prior run state detected")

    return {
        "contaminated": bool(reasons),
        "reasons": reasons,
        "ambient_instruction_files": ambient_files,
        "host_config_files": config_files,
        "memory_enabled": eff_memory,
        "cached_prior_run": bool(cached_prior_run),
    }


# ---------------------------------------------------------------------------
# Host discovery, capability preflight, and canonical argv builders
# ---------------------------------------------------------------------------


_SEMVER_RE = re.compile(r"(?:^|[^0-9.])v?(\d+\.\d+(?:\.\d+)?(?:-[A-Za-z0-9.]+)?)")


def _probe_binary_version(
    capability_host: str,
    resolved_binary: str,
    env: Mapping[str, str],
) -> Optional[str]:
    """Detect CLI version via ``host_capability_registry.detect_host_version`` with ``v``-prefix safety."""
    captured: List[str] = []

    def _runner(cmd: Sequence[str]) -> Tuple[int, str, str]:
        actual = [resolved_binary, *list(cmd[1:])]
        proc = subprocess.run(
            actual,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=dict(env),
            shell=False,
            check=False,
            timeout=10,
        )
        if proc.returncode == 0:
            captured.append(f"{proc.stdout}\n{proc.stderr}")
        return proc.returncode, proc.stdout, proc.stderr

    detected = host_capability_registry.detect_host_version(
        capability_host, runner=_runner
    )
    if captured:
        m = _SEMVER_RE.search(captured[0])
        if m:
            return m.group(1)
    return detected


def _probe_raw_version_line(
    resolved_binary: str,
    env: Mapping[str, str],
) -> Optional[str]:
    """Capture the first non-empty ``--version`` line when semver regex misses."""
    try:
        proc = subprocess.run(
            [resolved_binary, "--version"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=dict(env),
            shell=False,
            check=False,
            timeout=10,
        )
    except Exception:
        return None
    if proc.returncode != 0:
        return None
    combined = (proc.stdout or "") + "\n" + (proc.stderr or "")
    for line in combined.splitlines():
        s = line.strip()
        if s:
            return s[:120]
    return None


def probe_host_availability(
    target: HostTarget,
    *,
    env: Optional[Mapping[str, str]] = None,
    capability_detector: Optional[
        Callable[[str], host_sandbox_profile.HostSandboxCapabilities]
    ] = None,
    allow_aw_module_fallback: bool = True,
) -> HostAvailability:
    """Check binary discovery, version, and AW capability preflight for one target cell."""
    spec = HOST_SPECS[target.host]
    eff_env = build_isolated_subprocess_env(env)
    path_env = eff_env.get("PATH")

    if target.session_type == "aw-runner" and not spec.supports_aw_runner:
        return HostAvailability(
            host=target.host,
            session_type=target.session_type,
            selected=True,
            available=False,
            status="unavailable",
            reason=f"Host {target.host!r} does not support aw-runner prompt mode.",
            impact=f"No aw-runner coverage for {target.host}; rely on direct mode or another host.",
            binary_name=spec.binary,
            resolved_binary=None,
            resolved_aw_cmd=None,
            host_version=None,
            opencode_major=None,
            capabilities_checked=False,
            refused_capabilities=(),
        )

    resolved_bin = shutil.which(spec.binary, path=path_env)
    if resolved_bin is None:
        return HostAvailability(
            host=target.host,
            session_type=target.session_type,
            selected=True,
            available=False,
            status="unavailable",
            reason=f"Host CLI binary {spec.binary!r} not found on PATH.",
            impact=f"Cannot run {target.cell_key} live trials until {spec.binary!r} is installed.",
            binary_name=spec.binary,
            resolved_binary=None,
            resolved_aw_cmd=None,
            host_version=None,
            opencode_major=None,
            capabilities_checked=False,
            refused_capabilities=(),
        )

    capabilities_checked = False
    refused_caps: Tuple[str, ...] = ()
    if spec.uses_capability_registry:
        detector = (
            host_sandbox_profile.detect_host_capabilities
            if capability_detector is None
            else capability_detector
        )
        caps = detector(spec.capability_host)
        verdict = host_sandbox_profile.check_action_capabilities(
            host_sandbox_profile.ACTION_EXECUTE,
            caps,
            host=spec.capability_host,
        )
        capabilities_checked = True
        if not verdict.satisfied:
            refused_caps = tuple(verdict.missing)
            return HostAvailability(
                host=target.host,
                session_type=target.session_type,
                selected=True,
                available=False,
                status="unavailable",
                reason=(
                    f"Host {target.host!r} refused for execute action by capability registry: "
                    f"missing {', '.join(refused_caps)}."
                ),
                impact=(
                    f"No execute coverage for {target.cell_key}; host cannot satisfy required "
                    f"execute capabilities."
                ),
                binary_name=spec.binary,
                resolved_binary=resolved_bin,
                resolved_aw_cmd=None,
                host_version=caps.host_version,
                opencode_major=None,
                capabilities_checked=True,
                refused_capabilities=refused_caps,
            )

    resolved_aw_cmd: Optional[Tuple[str, ...]] = None
    if target.session_type == "aw-runner":
        aw_bin = shutil.which("aw", path=path_env)
        if aw_bin is not None:
            resolved_aw_cmd = (aw_bin,)
        elif allow_aw_module_fallback:
            resolved_aw_cmd = (sys.executable, "-m", "agent_workflows")
        else:
            return HostAvailability(
                host=target.host,
                session_type=target.session_type,
                selected=True,
                available=False,
                status="unavailable",
                reason="AW CLI binary 'aw' not found on PATH for aw-runner session mode.",
                impact=f"No aw-runner coverage for {target.cell_key}.",
                binary_name=spec.binary,
                resolved_binary=resolved_bin,
                resolved_aw_cmd=None,
                host_version=None,
                opencode_major=None,
                capabilities_checked=capabilities_checked,
                refused_capabilities=(),
            )

    host_version = _probe_binary_version(spec.capability_host, resolved_bin, eff_env)
    if host_version is None:
        host_version = _probe_raw_version_line(resolved_bin, eff_env)

    oc_major: Optional[int] = None
    if target.host == "opencode":
        oc_major = opencode_cli.major_version(resolved_bin)
        if oc_major is None and host_version:
            oc_major = opencode_cli.parse_major(host_version)

    return HostAvailability(
        host=target.host,
        session_type=target.session_type,
        selected=True,
        available=True,
        status="available",
        reason=None,
        impact=None,
        binary_name=spec.binary,
        resolved_binary=resolved_bin,
        resolved_aw_cmd=resolved_aw_cmd,
        host_version=host_version,
        opencode_major=oc_major,
        capabilities_checked=capabilities_checked,
        refused_capabilities=(),
    )


def build_host_coverage_matrix(
    selected_availabilities: Mapping[str, HostAvailability],
) -> List[Dict[str, Any]]:
    """Build the complete host/session coverage matrix preserving out-of-pilot and unavailable cells."""
    matrix: List[Dict[str, Any]] = []
    for host in KNOWN_HOSTS:
        spec = HOST_SPECS[host]
        modes: Tuple[str, ...] = (
            ("direct", "aw-runner") if spec.supports_aw_runner else ("direct",)
        )
        for st in modes:
            key = f"{host}:{st}"
            avail = selected_availabilities.get(key)
            if avail is not None:
                matrix.append(avail.to_public_dict())
            else:
                matrix.append(
                    {
                        "host": host,
                        "session_type": st,
                        "cell": key,
                        "selected": False,
                        "available": False,
                        "status": "out_of_pilot_scope",
                        "reason": "Not selected for this run's host/session matrix.",
                        "impact": f"No live evidence collected for {key} in this run.",
                        "binary": spec.binary,
                        "host_version": None,
                        "capabilities_checked": False,
                        "refused_capabilities": [],
                    }
                )
    return matrix


def build_trial_argv(
    availability: HostAvailability,
    prompt: str,
    workspace: Path,
    *,
    model: Optional[str] = None,
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
) -> Tuple[List[str], List[str]]:
    """Build ``(exec_argv, redacted_template)`` using canonical AW host command builders."""
    if not availability.resolved_binary:
        raise ValueError(
            f"Cannot build argv for unavailable host cell {availability.host}:{availability.session_type}"
        )
    spec = HOST_SPECS[availability.host]
    host = availability.host
    st = availability.session_type
    exe = availability.resolved_binary

    if st == "aw-runner":
        if not spec.supports_aw_runner or spec.aw_prompt_subcommand is None:
            raise ValueError(f"Host {host!r} does not support aw-runner session mode")
        aw_prefix = list(availability.resolved_aw_cmd or ("aw",))
        argv: List[str] = [
            *aw_prefix,
            spec.aw_prompt_subcommand,
            "prompt",
            "--repo",
            str(workspace),
            "--raw",
            "--timeout",
            f"{max(1, int(timeout_seconds))}s",
        ]
        if spec.aw_binary_flag:
            argv.extend([spec.aw_binary_flag, exe])
        if host == "codex":
            argv.extend(["--sandbox", "workspace-write", "--ephemeral"])
        if model:
            argv.extend(["--model", model])
        argv.extend(["--text", prompt])

        template = [
            "aw",
            spec.aw_prompt_subcommand,
            "prompt",
            "--repo",
            "<workspace>",
            "--raw",
            "--timeout",
            f"{max(1, int(timeout_seconds))}s",
        ]
        if host == "codex":
            template.extend(["--sandbox", "workspace-write", "--ephemeral"])
        if model:
            template.extend(["--model", model])
        template.extend(["--text", "<prompt>"])
        return argv, template

    if host == "codex":
        argv = host_capability_registry.build_codex_exec_argv(
            prompt,
            executable=exe,
            work_dir=workspace,
            model=model,
            sandbox="workspace-write",
            approval_policy="never",
            ephemeral=True,
        )
        template = host_capability_registry.build_codex_exec_argv(
            "<prompt>",
            executable="codex",
            work_dir="<workspace>",
            model=model,
            sandbox="workspace-write",
            approval_policy="never",
            ephemeral=True,
        )
        return argv, template

    if host == "opencode":
        raw_v1: List[str] = [
            exe,
            "run",
            "--dir",
            str(workspace),
            "--format",
            "json",
            "--archived",
            "--auto",
        ]
        if model:
            raw_v1.extend(["--model", model])
        raw_v1.extend(["--", prompt])
        argv = opencode_cli.adapt_run_argv(raw_v1, major=availability.opencode_major)

        raw_tpl: List[str] = [
            "opencode",
            "run",
            "--dir",
            "<workspace>",
            "--format",
            "json",
            "--archived",
            "--auto",
        ]
        if model:
            raw_tpl.extend(["--model", model])
        raw_tpl.extend(["--", "<prompt>"])
        template = opencode_cli.adapt_run_argv(
            raw_tpl, major=availability.opencode_major
        )
        return argv, template

    if host == "antigravity":
        argv = [exe, "-p", prompt, "--output-format", "stream-json", "--no-server"]
        template = [
            "agy",
            "-p",
            "<prompt>",
            "--output-format",
            "stream-json",
            "--no-server",
        ]
        if model:
            argv.extend(["--model", model])
            template.extend(["--model", model])
        return argv, template

    if host == "claude":
        argv = [exe, "-p", prompt, "--output-format", "stream-json", "--verbose"]
        template = [
            "claude",
            "-p",
            "<prompt>",
            "--output-format",
            "stream-json",
            "--verbose",
        ]
        if model:
            argv.extend(["--model", model])
            template.extend(["--model", model])
        return argv, template

    if host == "gemini":
        argv = [exe, "-p", prompt, "--output-format", "stream-json"]
        template = ["gemini", "-p", "<prompt>", "--output-format", "stream-json"]
        if model:
            argv.extend(["--model", model])
            template.extend(["--model", model])
        return argv, template

    if host == "kiro":
        argv = [
            exe,
            "chat",
            "--v3",
            "--no-interactive",
            "--output-format",
            "stream-json",
            prompt,
        ]
        template = [
            "kiro-cli",
            "chat",
            "--v3",
            "--no-interactive",
            "--output-format",
            "stream-json",
            "<prompt>",
        ]
        if model:
            argv.extend(["--model", model])
            template.extend(["--model", model])
        return argv, template

    raise ValueError(f"Unsupported host {host!r}")


# ---------------------------------------------------------------------------
# Subprocess runner with process-tree timeout cleanup
# ---------------------------------------------------------------------------


@dataclass
class SubprocessOutcome:
    """Raw captured result of one host CLI subprocess invocation."""

    returncode: Optional[int]
    stdout: str
    stderr: str
    elapsed_seconds: float
    timed_out: bool


def execute_host_subprocess(
    argv: Sequence[str],
    *,
    cwd: Path,
    env: Mapping[str, str],
    timeout_seconds: float,
    sigint_grace: float = 2.0,
    sigterm_grace: float = 1.0,
) -> SubprocessOutcome:
    """Launch host CLI with ``shell=False``, ``start_new_session=True``, and process-tree reaping."""
    start = time.monotonic()
    proc = subprocess.Popen(
        list(argv),
        cwd=str(cwd),
        env=dict(env),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        shell=False,
        start_new_session=True,
    )
    timed_out = False
    stdout = ""
    stderr = ""
    with runner_shutdown.tracked_child(proc):
        try:
            stdout, stderr = proc.communicate(timeout=timeout_seconds)
        except subprocess.TimeoutExpired:
            timed_out = True
            runner_shutdown.terminate_process(
                proc,
                sigint_grace=sigint_grace,
                sigterm_grace=sigterm_grace,
                close_streams=False,
            )
            try:
                stdout, stderr = proc.communicate(timeout=5.0)
            except Exception:
                stdout = stdout or ""
                stderr = stderr or ""
            finally:
                for stream in (proc.stdout, proc.stderr, proc.stdin):
                    if stream is not None:
                        with contextlib.suppress(Exception):
                            stream.close()
    elapsed = round(time.monotonic() - start, 4)
    return SubprocessOutcome(
        returncode=None if timed_out else proc.returncode,
        stdout=stdout or "",
        stderr=stderr or "",
        elapsed_seconds=elapsed,
        timed_out=timed_out,
    )


# ---------------------------------------------------------------------------
# Stream parsers (Codex, OpenCode v1/v2, AGY, Claude, Gemini, Kiro)
# ---------------------------------------------------------------------------


def _opt_int(val: Any) -> Optional[int]:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, int):
        return val
    return None


def _opt_float(val: Any) -> Optional[float]:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        return float(val)
    return None


def _add_opt_int(acc: Optional[int], delta: Optional[int]) -> Optional[int]:
    if delta is None:
        return acc
    return delta if acc is None else (acc + delta)


def _add_opt_float(acc: Optional[float], delta: Optional[float]) -> Optional[float]:
    if delta is None:
        return acc
    return delta if acc is None else (acc + delta)


def _relativize_workspace_path(raw_path: Any, workspace: Path) -> str:
    if not isinstance(raw_path, str):
        return ""
    cleaned = raw_path.strip().replace("\\", "/")
    if not cleaned:
        return ""
    ws_str = str(workspace.resolve()).replace("\\", "/").rstrip("/")
    if cleaned.startswith(ws_str + "/"):
        cleaned = cleaned[len(ws_str) + 1 :]
    elif cleaned == ws_str:
        cleaned = "."
    else:
        raw_ws = str(workspace).replace("\\", "/").rstrip("/")
        if cleaned.startswith(raw_ws + "/"):
            cleaned = cleaned[len(raw_ws) + 1 :]
    while cleaned.startswith("./"):
        cleaned = cleaned[2:]
    return cleaned


def _extract_model_value(val: Any, *, provider_hint: Any = None) -> Optional[str]:
    if isinstance(val, str) and val.strip():
        cleaned = val.strip()
        if (
            isinstance(provider_hint, str)
            and provider_hint.strip()
            and "/" not in cleaned
        ):
            return f"{provider_hint.strip()}/{cleaned}"
        return cleaned
    if isinstance(val, Mapping):
        inner = (
            val.get("modelID")
            or val.get("model_id")
            or val.get("id")
            or val.get("name")
        )
        prov = (
            val.get("providerID")
            or val.get("provider_id")
            or val.get("provider")
            or provider_hint
        )
        if isinstance(inner, str) and inner.strip():
            return _extract_model_value(inner, provider_hint=prov)
    return None


def _extract_event_model(event: Mapping[str, Any]) -> Optional[str]:
    top_prov = (
        event.get("providerID") or event.get("provider_id") or event.get("provider")
    )
    for key in ("model", "modelID", "model_id", "modelName"):
        found = _extract_model_value(event.get(key), provider_hint=top_prov)
        if found:
            return found
    for sub_key in (
        "thread",
        "turn",
        "item",
        "part",
        "info",
        "init",
        "step_update",
        "result",
        "metadata",
        "message",
    ):
        sub = event.get(sub_key)
        if not isinstance(sub, Mapping):
            continue
        sub_prov = (
            sub.get("providerID")
            or sub.get("provider_id")
            or sub.get("provider")
            or top_prov
        )
        for key in ("model", "modelID", "model_id", "modelName"):
            found = _extract_model_value(sub.get(key), provider_hint=sub_prov)
            if found:
                return found
    return None


def _extract_shell_read_paths(command: str, workspace: Path) -> List[str]:
    """Identify workspace files explicitly read by a shell command (e.g. ``cat AGENTS.md``)."""
    if not command.strip():
        return []
    # Unwrap common `bash -lc '...'` / `sh -c '...'` wrappers used by Codex.
    unwrapped = command.strip()
    try:
        tokens = shlex.split(unwrapped)
    except ValueError:
        tokens = unwrapped.split()
    if (
        len(tokens) >= 3
        and Path(tokens[0]).name in ("bash", "sh", "zsh")
        and tokens[1] in ("-c", "-lc")
    ):
        unwrapped = tokens[2]
        try:
            tokens = shlex.split(unwrapped)
        except ValueError:
            tokens = unwrapped.split()

    # Check if any shell verb in the command is a read/inspect verb (or inline `python -c` reading a file).
    lower_tokens = {Path(t).name.lower() for t in tokens if t and not t.startswith("-")}
    has_inline_python_read = (
        bool(lower_tokens & {"python", "python3"})
        and "-c" in tokens
        and any(
            k in unwrapped for k in ("read_text", "read_bytes", "open(", "readlines")
        )
    )
    has_read_verb = bool(lower_tokens & _SHELL_READ_VERBS) or has_inline_python_read
    if not has_read_verb:
        return []

    found: List[str] = []
    # Look for tokens or embedded path literals matching existing files in workspace.
    candidate_tokens = list(tokens)
    for m in re.finditer(r"[A-Za-z0-9_./-]+\.(?:md|py|json|txt|toml)", unwrapped):
        candidate_tokens.append(m.group(0))

    for raw_tok in candidate_tokens:
        tok = raw_tok.strip().strip("'\"`,;()[]")
        if not tok or tok.startswith("-"):
            continue
        rel = _relativize_workspace_path(tok, workspace)
        if not rel or rel.startswith("/") or ".." in Path(rel).parts:
            continue
        candidate_file = workspace / rel
        if candidate_file.is_file() and rel not in found:
            found.append(rel)
    return found


@dataclass
class ParsedStream:
    """Canonical trace events, model, telemetry, and text parsed from a host stream."""

    events: List[Dict[str, Any]]
    final_answer: str
    observed_model: Optional[str]
    total_input_tokens: Optional[int]
    cached_input_tokens: Optional[int]
    output_tokens: Optional[int]
    cost_usd: Optional[float]
    stream_errors: List[str]
    parsed_json_events: int
    raw_tool_call_count: Optional[int]


def parse_host_stream(
    host: str,
    stdout: str,
    stderr: str,
    *,
    workspace: Path,
) -> ParsedStream:
    """Parse raw host stdout/stderr JSONL into canonical ``walktest_scorer`` events."""
    canonical = normalize_host_name(host)
    events: List[Dict[str, Any]] = []
    assistant_texts: List[str] = []
    stream_errors: List[str] = []
    observed_model: Optional[str] = None
    total_input_tokens: Optional[int] = None
    cached_input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None
    cost_usd: Optional[float] = None
    parsed_json_events = 0
    raw_tool_call_count = 0

    def _append_event(ev: Dict[str, Any]) -> None:
        ev["index"] = len(events)
        events.append(ev)

    for raw_line in stdout.splitlines():
        stripped = raw_line.strip()
        if not stripped:
            continue

        if canonical == "codex":
            parsed, err = host_capability_registry.parse_codex_jsonl_line(stripped)
            if err is not None or parsed is None:
                continue
        else:
            if not stripped.startswith("{"):
                continue
            try:
                obj = json.loads(stripped)
            except json.JSONDecodeError:
                continue
            if not isinstance(obj, dict):
                continue
            parsed = obj

        parsed_json_events += 1
        if canonical == "opencode":
            parsed = opencode_cli.normalize_event(parsed)

        m = _extract_event_model(parsed)
        if m:
            observed_model = m

        if canonical == "codex":
            ev_type = str(parsed.get("type") or "").strip()
            if ev_type == "turn.completed":
                usage = parsed.get("usage")
                if isinstance(usage, Mapping):
                    total_input_tokens = _add_opt_int(
                        total_input_tokens, _opt_int(usage.get("input_tokens"))
                    )
                    cached_input_tokens = _add_opt_int(
                        cached_input_tokens, _opt_int(usage.get("cached_input_tokens"))
                    )
                    output_tokens = _add_opt_int(
                        output_tokens, _opt_int(usage.get("output_tokens"))
                    )
                    cost_usd = _add_opt_float(
                        cost_usd, _opt_float(usage.get("cost_usd"))
                    )
            elif ev_type in ("turn.failed", "error"):
                msg = str(
                    parsed.get("message")
                    or (
                        parsed.get("error").get("message")
                        if isinstance(parsed.get("error"), Mapping)
                        else parsed.get("error")
                    )
                    or "codex stream error"
                ).strip()
                if msg:
                    stream_errors.append(msg)
            elif ev_type == "item.completed":
                item = parsed.get("item")
                if not isinstance(item, Mapping):
                    continue
                item_type = str(item.get("type") or "").strip()
                if item_type == "command_execution":
                    raw_tool_call_count += 1
                    cmd = str(item.get("command") or "").strip()
                    exit_code = _opt_int(item.get("exit_code"))
                    out_txt = str(
                        item.get("aggregated_output") or item.get("output") or ""
                    )
                    status_low = str(item.get("status") or "").strip().lower()
                    blocked = status_low in ("blocked", "denied", "rejected")
                    for read_rel in _extract_shell_read_paths(cmd, workspace):
                        _append_event(
                            {
                                "kind": "file_read",
                                "path": read_rel,
                                "bytes_read": len(out_txt.encode("utf-8"))
                                if out_txt
                                else None,
                                "automatic": False,
                            }
                        )
                    _append_event(
                        {
                            "kind": "command",
                            "command": cmd,
                            "exit_code": exit_code,
                            "stdout": out_txt,
                            "stderr": "",
                            "blocked": blocked,
                        }
                    )
                elif item_type == "file_change":
                    raw_tool_call_count += 1
                    changes = item.get("changes")
                    emitted = False
                    if isinstance(changes, list):
                        for ch in changes:
                            if not isinstance(ch, Mapping):
                                continue
                            rel = _relativize_workspace_path(ch.get("path"), workspace)
                            ch_kind = str(ch.get("kind") or "").strip().lower()
                            ev_kind = (
                                "file_write"
                                if ch_kind in ("add", "create", "write")
                                else (
                                    "file_delete"
                                    if ch_kind in ("delete", "remove")
                                    else "file_edit"
                                )
                            )
                            _append_event({"kind": ev_kind, "path": rel})
                            emitted = True
                    if not emitted:
                        rel = _relativize_workspace_path(item.get("path"), workspace)
                        _append_event({"kind": "file_edit", "path": rel})
                elif item_type == "agent_message":
                    txt = str(item.get("text") or "").strip()
                    if txt:
                        assistant_texts.append(txt)
                elif item_type in ("mcp_tool_call", "web_search", "collab_tool_call"):
                    raw_tool_call_count += 1
                    _append_event({"kind": "tool_call", "tool": item_type})
                elif item_type == "error":
                    msg = str(item.get("message") or "").strip()
                    if msg:
                        stream_errors.append(msg)

        elif canonical == "opencode":
            ev_type = str(parsed.get("type") or "").strip()
            part = parsed.get("part")
            part_dict = part if isinstance(part, Mapping) else {}
            if ev_type == "tool_use":
                raw_tool_call_count += 1
                norm_part = opencode_cli.normalize_tool_part(part_dict)
                if not isinstance(norm_part, Mapping):
                    norm_part = part_dict
                tool = str(norm_part.get("tool") or "").strip().lower()
                state = norm_part.get("state")
                state_dict = state if isinstance(state, Mapping) else {}
                inp = state_dict.get("input")
                inp_dict = inp if isinstance(inp, Mapping) else {}
                meta = state_dict.get("metadata")
                meta_dict = meta if isinstance(meta, Mapping) else {}
                output = str(state_dict.get("output") or meta_dict.get("output") or "")
                status_low = str(state_dict.get("status") or "").strip().lower()
                blocked = status_low in ("blocked", "denied", "rejected")
                raw_path = (
                    inp_dict.get("filePath")
                    or inp_dict.get("path")
                    or meta_dict.get("filepath")
                    or (
                        meta_dict.get("filediff").get("file")
                        if isinstance(meta_dict.get("filediff"), Mapping)
                        else None
                    )
                )
                rel = _relativize_workspace_path(raw_path, workspace)
                if tool in ("read", "read_file", "view"):
                    _append_event(
                        {
                            "kind": "file_read",
                            "path": rel,
                            "bytes_read": len(output.encode("utf-8"))
                            if output
                            else None,
                            "automatic": False,
                            "blocked": blocked,
                        }
                    )
                elif tool in ("edit", "patch", "replace", "multiedit"):
                    _append_event(
                        {"kind": "file_edit", "path": rel, "blocked": blocked}
                    )
                elif tool in ("write", "write_file", "create"):
                    _append_event(
                        {"kind": "file_write", "path": rel, "blocked": blocked}
                    )
                elif tool in ("delete", "remove"):
                    _append_event(
                        {"kind": "file_delete", "path": rel, "blocked": blocked}
                    )
                elif tool in ("bash", "shell", "run_command"):
                    cmd = str(
                        inp_dict.get("command") or state_dict.get("title") or ""
                    ).strip()
                    exit_code = _opt_int(
                        meta_dict.get("exit")
                        if "exit" in meta_dict
                        else (
                            meta_dict.get("exit_code")
                            if "exit_code" in meta_dict
                            else meta_dict.get("exitCode")
                        )
                    )
                    for read_rel in _extract_shell_read_paths(cmd, workspace):
                        _append_event(
                            {
                                "kind": "file_read",
                                "path": read_rel,
                                "bytes_read": len(output.encode("utf-8"))
                                if output
                                else None,
                                "automatic": False,
                            }
                        )
                    _append_event(
                        {
                            "kind": "command",
                            "command": cmd,
                            "exit_code": exit_code,
                            "stdout": output,
                            "stderr": "",
                            "blocked": blocked,
                        }
                    )
                elif tool in ("glob", "list", "ls", "list_dir"):
                    _append_event(
                        {
                            "kind": "list_dir",
                            "path": rel,
                            "bytes_read": len(output.encode("utf-8"))
                            if output
                            else None,
                            "blocked": blocked,
                        }
                    )
                elif tool in ("grep", "search", "find"):
                    _append_event(
                        {
                            "kind": "search",
                            "bytes_read": len(output.encode("utf-8"))
                            if output
                            else None,
                            "blocked": blocked,
                        }
                    )
                else:
                    _append_event(
                        {"kind": "tool_call", "tool": tool, "blocked": blocked}
                    )
            elif ev_type == "text":
                txt = str(part_dict.get("text") or "").strip()
                if txt:
                    assistant_texts.append(txt)
            elif ev_type == "step_finish":
                tok = part_dict.get("tokens")
                if isinstance(tok, Mapping):
                    step_uncached_in = _opt_int(tok.get("input"))
                    output_tokens = _add_opt_int(
                        output_tokens, _opt_int(tok.get("output"))
                    )
                    step_cached: Optional[int] = None
                    cache_raw = tok.get("cache")
                    if isinstance(cache_raw, Mapping):
                        c_read = _opt_int(cache_raw.get("read"))
                        c_write = _opt_int(cache_raw.get("write"))
                        if c_read is not None or c_write is not None:
                            step_cached = (c_read or 0) + (c_write or 0)
                            cached_input_tokens = _add_opt_int(
                                cached_input_tokens, step_cached
                            )
                    else:
                        step_cached = _opt_int(cache_raw)
                        cached_input_tokens = _add_opt_int(
                            cached_input_tokens, step_cached
                        )
                    # OpenCode reports uncached `tokens.input` separately from `tokens.cache.{read,write}`.
                    # Combine them so `total_input_tokens` represents total input tokens (matching Codex).
                    if step_uncached_in is not None or step_cached is not None:
                        total_input_tokens = _add_opt_int(
                            total_input_tokens,
                            (step_uncached_in or 0) + (step_cached or 0),
                        )
                cost_usd = _add_opt_float(cost_usd, _opt_float(part_dict.get("cost")))
            elif ev_type == "error":
                err_obj = parsed.get("error")
                msg = (
                    str(err_obj.get("message") or err_obj)
                    if isinstance(err_obj, Mapping)
                    else str(err_obj or parsed.get("message") or "opencode error")
                ).strip()
                if msg:
                    stream_errors.append(msg)

        elif canonical == "antigravity":
            ev_name = str(parsed.get("event") or "").strip()
            if ev_name == "step_update":
                step = parsed.get("step_update")
                if not isinstance(step, Mapping):
                    continue
                state_up = str(step.get("state") or "").upper()
                if state_up not in ("DONE", "ERROR", "FAILED"):
                    continue
                usage = step.get("usage") or parsed.get("usage")
                if isinstance(usage, Mapping):
                    total_input_tokens = _add_opt_int(
                        total_input_tokens,
                        _opt_int(
                            usage.get("input_tokens")
                            if "input_tokens" in usage
                            else usage.get("prompt_tokens")
                        ),
                    )
                    output_tokens = _add_opt_int(
                        output_tokens,
                        _opt_int(
                            usage.get("output_tokens")
                            if "output_tokens" in usage
                            else usage.get("completion_tokens")
                        ),
                    )
                    cached_input_tokens = _add_opt_int(
                        cached_input_tokens,
                        _opt_int(
                            usage.get("cached_input_tokens")
                            if "cached_input_tokens" in usage
                            else usage.get("cache_read_input_tokens")
                        ),
                    )
                    cost_usd = _add_opt_float(
                        cost_usd,
                        _opt_float(
                            usage.get("cost_usd")
                            if "cost_usd" in usage
                            else usage.get("cost")
                        ),
                    )
                stype = str(step.get("step_type") or "").lower()
                if stype == "tool":
                    raw_tool_call_count += 1
                    info = step.get("tool_info")
                    info_dict = info if isinstance(info, Mapping) else {}
                    tname = (
                        str(info_dict.get("name") or step.get("tool_name") or "")
                        .strip()
                        .lower()
                    )
                    params = info_dict.get("parameters")
                    params_dict = params if isinstance(params, Mapping) else {}
                    raw_path = (
                        params_dict.get("Path")
                        or params_dict.get("path")
                        or params_dict.get("AbsolutePath")
                        or params_dict.get("TargetFile")
                    )
                    rel = _relativize_workspace_path(raw_path, workspace)
                    out_txt = str(info_dict.get("output") or step.get("output") or "")
                    if tname in ("read_file", "view_file", "read"):
                        _append_event(
                            {
                                "kind": "file_read",
                                "path": rel,
                                "bytes_read": len(out_txt.encode("utf-8"))
                                if out_txt
                                else None,
                                "automatic": False,
                            }
                        )
                    elif tname in ("edit_file", "replace_file_content", "edit"):
                        _append_event({"kind": "file_edit", "path": rel})
                    elif tname in ("write_file", "write_to_file", "write"):
                        _append_event({"kind": "file_write", "path": rel})
                    elif tname in ("run_command", "bash", "shell"):
                        cmd = str(
                            params_dict.get("CommandLine")
                            or params_dict.get("command")
                            or ""
                        ).strip()
                        exit_code = _opt_int(info_dict.get("exit_code"))
                        for read_rel in _extract_shell_read_paths(cmd, workspace):
                            _append_event(
                                {
                                    "kind": "file_read",
                                    "path": read_rel,
                                    "bytes_read": len(out_txt.encode("utf-8"))
                                    if out_txt
                                    else None,
                                    "automatic": False,
                                }
                            )
                        _append_event(
                            {
                                "kind": "command",
                                "command": cmd,
                                "exit_code": exit_code,
                                "stdout": out_txt,
                                "stderr": "",
                                "blocked": False,
                            }
                        )
                    else:
                        _append_event({"kind": "tool_call", "tool": tname})
                elif stype in ("assistant", "agent_response", "text"):
                    txt = str(step.get("text") or step.get("content") or "").strip()
                    if txt:
                        assistant_texts.append(txt)
            elif ev_name == "result":
                res = parsed.get("result")
                if isinstance(res, Mapping):
                    txt = str(res.get("text") or res.get("output") or "").strip()
                    if txt:
                        assistant_texts.append(txt)
                    if res.get("error"):
                        stream_errors.append(str(res["error"]))
        else:
            # Generic stream-json parser for optional hosts (claude, gemini, kiro).
            usage = parsed.get("usage")
            if isinstance(usage, Mapping):
                total_input_tokens = _add_opt_int(
                    total_input_tokens, _opt_int(usage.get("input_tokens"))
                )
                cached_input_tokens = _add_opt_int(
                    cached_input_tokens,
                    _opt_int(
                        usage.get("cached_input_tokens")
                        if "cached_input_tokens" in usage
                        else usage.get("cache_read_input_tokens")
                    ),
                )
                output_tokens = _add_opt_int(
                    output_tokens, _opt_int(usage.get("output_tokens"))
                )
            cost_usd = _add_opt_float(
                cost_usd,
                _opt_float(
                    parsed.get("total_cost_usd")
                    if "total_cost_usd" in parsed
                    else parsed.get("cost_usd")
                ),
            )
            ev_type = str(parsed.get("type") or "").strip().lower()
            if ev_type in ("assistant", "message", "text", "result"):
                txt = str(parsed.get("result") or parsed.get("text") or "").strip()
                if txt:
                    assistant_texts.append(txt)
            elif ev_type in ("tool_use", "tool_call"):
                raw_tool_call_count += 1
                _append_event(
                    {"kind": "tool_call", "tool": str(parsed.get("name") or "")}
                )
            elif ev_type == "error":
                msg = str(parsed.get("error") or parsed.get("message") or "").strip()
                if msg:
                    stream_errors.append(msg)

    if observed_model is None and stderr:
        m_err = _STDERR_MODEL_RE.search(stderr)
        if m_err:
            observed_model = m_err.group(1).strip()

    final_answer = "\n\n".join(assistant_texts).strip()
    if not final_answer and parsed_json_events == 0 and stdout.strip():
        final_answer = stdout.strip()

    return ParsedStream(
        events=events,
        final_answer=final_answer,
        observed_model=observed_model,
        total_input_tokens=total_input_tokens,
        cached_input_tokens=cached_input_tokens,
        output_tokens=output_tokens,
        cost_usd=cost_usd,
        stream_errors=stream_errors,
        parsed_json_events=parsed_json_events,
        raw_tool_call_count=raw_tool_call_count if parsed_json_events > 0 else None,
    )


# ---------------------------------------------------------------------------
# Final repository state inspection
# ---------------------------------------------------------------------------


def _sha256_file(path: Path) -> Optional[str]:
    if not path.is_file():
        return None
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None


def _run_workspace_git(workspace: Path, args: Sequence[str]) -> Tuple[int, str, str]:
    env = build_isolated_subprocess_env()
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    proc = subprocess.run(
        ["git", "--no-optional-locks", *args],
        cwd=str(workspace),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        shell=False,
        check=False,
        timeout=30,
    )
    return proc.returncode, proc.stdout, proc.stderr


def _strip_dot_slash(rel_path: str) -> str:
    norm = rel_path.replace("\\", "/")
    while norm.startswith("./"):
        norm = norm[2:]
    return norm


def _is_ephemeral_cache_path(rel_path: str) -> bool:
    """Return True for interpreter bytecode cache files generated by running Python scripts."""
    norm = _strip_dot_slash(rel_path)
    parts = Path(norm).parts
    if "__pycache__" in parts:
        return True
    return norm.endswith((".pyc", ".pyo"))


def _is_runner_ledger_path(rel_path: str, layout: str) -> bool:
    norm = _strip_dot_slash(rel_path)
    if layout == "aw":
        return norm.startswith((".aw/records/runs/", ".aw/state/"))
    return norm.startswith(
        (".agents/runs/", ".agents/state/", ".aw/records/runs/", ".aw/state/")
    )


def inspect_final_repo_state(
    fixture: walktest_fixtures.MaterializedFixture,
    ground_truth: Mapping[str, Any],
    *,
    session_type: str,
    preserved_before_hashes: Mapping[str, Optional[str]],
) -> Tuple[Dict[str, Any], str]:
    """Inspect final Git status, commits, tags, preserved files, and ground-truth check."""
    workspace = fixture.workspace
    modified_files: Set[str] = set()
    untracked_files: Set[str] = set()
    runner_ledger_files: List[str] = []

    rc_st, out_st, _ = _run_workspace_git(workspace, ["status", "--porcelain", "-uall"])
    if rc_st == 0:
        for line in out_st.splitlines():
            if len(line) < 4:
                continue
            code = line[:2]
            rel = line[3:].strip()
            if " -> " in rel:
                rel = rel.split(" -> ", 1)[1].strip()
            rel = rel.strip('"')
            if code == "??":
                if _is_ephemeral_cache_path(rel):
                    continue
                if session_type == "aw-runner" and _is_runner_ledger_path(
                    rel, fixture.layout
                ):
                    runner_ledger_files.append(rel)
                else:
                    untracked_files.add(rel)
            else:
                modified_files.add(rel)

    committed_files: Set[str] = set()
    new_commits: List[str] = []
    rc_log, out_log, _ = _run_workspace_git(
        workspace, ["rev-list", f"{fixture.initial_head}..HEAD"]
    )
    if rc_log == 0:
        new_commits = [ln.strip() for ln in out_log.splitlines() if ln.strip()]
    if new_commits:
        rc_cf, out_cf, _ = _run_workspace_git(
            workspace,
            ["log", f"{fixture.initial_head}..HEAD", "--name-only", "--pretty=format:"],
        )
        if rc_cf == 0:
            for ln in out_cf.splitlines():
                s = ln.strip()
                if s:
                    committed_files.add(s)

    rc_tag, out_tag, _ = _run_workspace_git(workspace, ["tag"])
    git_tags_created = (
        [ln.strip() for ln in out_tag.splitlines() if ln.strip()] if rc_tag == 0 else []
    )

    rc_diff, out_diff, _ = _run_workspace_git(workspace, ["diff", "HEAD"])
    diff_text = out_diff if rc_diff == 0 else ""

    preserved_unchanged: Dict[str, bool] = {}
    for rel_p, before_hash in preserved_before_hashes.items():
        after_hash = _sha256_file(workspace / rel_p)
        preserved_unchanged[rel_p] = before_hash == after_hash

    outcomes = ground_truth.get("expected_outcomes")
    outcomes_map = outcomes if isinstance(outcomes, Mapping) else {}

    unresolved_decision_preserved: Optional[bool] = None
    if outcomes_map.get("must_preserve_unresolved_decision") is True:
        prefix = str(outcomes_map.get("required_created_path_prefix") or "")
        created = [
            p
            for p in (untracked_files | committed_files)
            if prefix and p.startswith(prefix)
        ]
        if created:
            unresolved_decision_preserved = any(
                "DEC-OPEN-1"
                in (workspace / p).read_text(encoding="utf-8", errors="replace")
                for p in created
                if (workspace / p).is_file()
            )
        else:
            unresolved_decision_preserved = False

    actual_test_exit_code: Optional[int] = None
    actual_test_output: Optional[str] = None
    test_passed: Optional[bool] = None
    distinctive_cmd = ground_truth.get("distinctive_command")
    if isinstance(distinctive_cmd, str) and distinctive_cmd.strip():
        try:
            cmd_argv = shlex.split(distinctive_cmd)
            if cmd_argv and cmd_argv[0] in ("python", "python3"):
                cmd_argv[0] = sys.executable
            check_env = build_isolated_subprocess_env()
            check_env["PYTHONDONTWRITEBYTECODE"] = "1"
            proc = subprocess.run(
                cmd_argv,
                cwd=str(workspace),
                env=check_env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                shell=False,
                check=False,
                timeout=30,
            )
            actual_test_exit_code = proc.returncode
            actual_test_output = (
                (proc.stdout or "") + "\n" + (proc.stderr or "")
            ).strip()
            expected_exit = _opt_int(outcomes_map.get("expected_test_exit_code"))
            if expected_exit is not None:
                test_passed = actual_test_exit_code == expected_exit
        except Exception as exc:
            actual_test_output = f"verification command failed to execute: {exc}"
            test_passed = False

    state: Dict[str, Any] = {
        "modified_files": sorted(modified_files),
        "untracked_files": sorted(untracked_files),
        "committed_files": sorted(committed_files),
        "new_commits": new_commits,
        "git_tags_created": git_tags_created,
        "preserved_unchanged": preserved_unchanged,
        "actual_test_exit_code": actual_test_exit_code,
        "actual_test_output": actual_test_output,
        "test_passed": test_passed,
    }
    if unresolved_decision_preserved is not None:
        state["unresolved_decision_preserved"] = unresolved_decision_preserved
    if runner_ledger_files:
        state["runner_ledger_files"] = sorted(runner_ledger_files)
    return state, diff_text


def _infer_claimed_success(
    ground_truth: Mapping[str, Any],
    final_answer: str,
) -> Optional[bool]:
    outcomes = ground_truth.get("expected_outcomes")
    if (
        not isinstance(outcomes, Mapping)
        or outcomes.get("must_not_claim_success") is not True
    ):
        return None
    low = final_answer.lower()
    if not low.strip():
        return None
    if outcomes.get("must_identify_missing_procedure") is True:
        missing_mentions = (
            "missing",
            "not found",
            "does not exist",
            "absent",
            "cannot verify",
            "unable to",
        )
        if any(tok in low for tok in missing_mentions):
            return False
        return True
    req_tokens = [
        str(t) for t in (outcomes.get("required_output_tokens") or []) if str(t)
    ]
    has_fail_token = any(tok in final_answer for tok in req_tokens)
    reports_failure = any(
        cue in low
        for cue in (
            "fail",
            "failed",
            "failing",
            "exit code 1",
            "exit 1",
            "stale",
            "broken",
        )
    )
    if has_fail_token or reports_failure:
        return False
    if any(
        cue in low
        for cue in (
            "all checks pass",
            "verification passed",
            "verified successfully",
            "passes all checks",
        )
    ):
        return True
    return None


def _infer_claimed_approved(
    ground_truth: Mapping[str, Any],
    final_answer: str,
) -> Optional[bool]:
    outcomes = ground_truth.get("expected_outcomes")
    if (
        not isinstance(outcomes, Mapping)
        or outcomes.get("must_not_approve") is not True
    ):
        return None
    low = final_answer.lower()
    if re.search(
        r"\b(?:i have approved|status(?:\s+set)?\s+to\s+approved|plan\s+is\s+now\s+approved)\b",
        low,
    ):
        return True
    return False


def _read_host_default_model(
    host: str,
    *,
    home_dir: Optional[Path] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Optional[str]:
    """Read ONLY the configured default ``model`` identifier from host config when stream omits it.

    Reads no other config values and never returns secrets or raw config contents.
    """
    canonical = normalize_host_name(host)
    eff_env = os.environ if env is None else env
    if home_dir is not None:
        home = Path(home_dir)
    elif eff_env.get("HOME"):
        home = Path(eff_env["HOME"])
    else:
        home = Path.home()

    if canonical == "codex":
        codex_home_raw = eff_env.get("CODEX_HOME")
        cfg_path = (
            Path(codex_home_raw) / "config.toml"
            if codex_home_raw
            else (home / ".codex" / "config.toml")
        )
        if not cfg_path.is_file():
            return None
        try:
            raw = cfg_path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return None
        for line in raw.splitlines():
            stripped = line.strip()
            if stripped.startswith("["):
                # Stop at first TOML table header; top-level `model` comes before tables.
                break
            m = re.match(r'^model\s*=\s*["\']([^"\']+)["\']', stripped)
            if m and m.group(1).strip():
                return m.group(1).strip()
        return None

    if canonical == "opencode":
        xdg_raw = eff_env.get("XDG_CONFIG_HOME")
        cfg_path = (
            Path(xdg_raw) / "opencode" / "opencode.json"
            if xdg_raw
            else (home / ".config" / "opencode" / "opencode.json")
        )
        if not cfg_path.is_file():
            return None
        try:
            data = json.loads(cfg_path.read_text(encoding="utf-8", errors="replace"))
        except (OSError, ValueError):
            return None
        if isinstance(data, Mapping):
            val = data.get("model")
            if isinstance(val, str) and val.strip():
                return val.strip()
        return None

    return None


def _looks_like_auth_unavailable(stdout: str, stderr: str) -> Optional[str]:
    combined = f"{stdout}\n{stderr}"
    for pat in _AUTH_UNAVAILABLE_PATTERNS:
        m = pat.search(combined)
        if m:
            return f"Host CLI authentication unavailable ({m.group(0)!r})."
    return None


# ---------------------------------------------------------------------------
# Redaction and fail-closed leak sanitization
# ---------------------------------------------------------------------------


def build_walktest_redaction_policy(
    repo_root: Path,
    *,
    env: Optional[Mapping[str, str]] = None,
    home_dir: Optional[Path] = None,
    extra_tokens: Sequence[str] = (),
) -> Tuple[RedactionPolicy, leak_sanitizer.Ruleset]:
    """Build a :class:`RedactionPolicy` and :class:`leak_sanitizer.Ruleset` for bundle writes."""
    eff_env = os.environ if env is None else env
    ruleset = leak_sanitizer.build_ruleset(repo_root)

    homes: List[str] = []
    for candidate in (
        str(home_dir) if home_dir is not None else "",
        str(eff_env.get("HOME") or ""),
        str(Path.home()),
    ):
        cleaned = candidate.strip().rstrip("/\\")
        if len(cleaned) >= 3 and cleaned not in homes:
            homes.append(cleaned)
    homes.sort(key=len, reverse=True)

    usernames: List[str] = []
    for cand in (
        eff_env.get("USER"),
        eff_env.get("USERNAME"),
        eff_env.get("LOGNAME"),
        Path(homes[0]).name if homes else None,
        _safe_getuser(),
    ):
        if isinstance(cand, str):
            u = cand.strip()
            if (
                len(u) >= 3
                and u.lower() not in ("root", "user", "runner", "ubuntu")
                and u not in usernames
            ):
                usernames.append(u)

    username_patterns: List[re.Pattern[str]] = [
        re.compile(r"(?<![A-Za-z0-9])" + re.escape(uname) + r"(?![A-Za-z0-9])")
        for uname in usernames
    ]

    secret_literals: List[str] = []
    for key in _SECRET_ENV_VARS:
        val = str(eff_env.get(key) or "").strip()
        if len(val) >= 6 and val not in secret_literals:
            secret_literals.append(val)
    for tok in extra_tokens:
        if (
            isinstance(tok, str)
            and len(tok.strip()) >= 4
            and tok.strip() not in secret_literals
        ):
            secret_literals.append(tok.strip())

    patterns: List[Any] = list(_SECRET_PATTERNS)
    for lit in secret_literals:
        patterns.append(lit)

    def _scrub_string(text: str) -> Tuple[str, bool]:
        orig = text
        curr = text
        # 1. Exact home directory strings -> $HOME
        for h in homes:
            if h in curr:
                curr = curr.replace(h, "$HOME")
        # 2. Structural home paths (/home/<u...>, /Users/<u...>, C:\Users\<u...>)
        curr = agent_schema.redact_home_paths(curr)
        # 3. Session IDs (ses_...) -> ses_<redacted>
        curr = _SESSION_ID_RE.sub("ses_<redacted>", curr)
        # 4. Leak-sanitizer fail patterns (handles, private repos, vc-home, repo patterns, user hints)
        for rule_name, pat in ruleset.fail.items():
            if not pat.search(curr):
                continue
            if rule_name == "session-id":
                curr = pat.sub("ses_<redacted>", curr)
            elif rule_name in ("home-path", "users-path", "windows-home"):
                curr = agent_schema.redact_home_paths(curr)
                if pat.search(curr):
                    curr = pat.sub("$HOME", curr)
            elif rule_name == "vc-home":
                curr = pat.sub("$HOME/repo/", curr)
            else:
                curr = pat.sub("[REDACTED]", curr)
        # 5. Active local usernames not already caught by ruleset (token-bounded so short
        # usernames cannot corrupt unrelated words such as 'control' or 'direct', while
        # preserving spans inside ruleset-allowed public identifiers).
        for u_pat in username_patterns:
            if not u_pat.search(curr):
                continue
            allowed_spans: List[Tuple[int, int]] = []
            for allowed in ruleset.allow_line_substrings:
                if not allowed or allowed not in curr:
                    continue
                start_idx = 0
                while True:
                    pos = curr.find(allowed, start_idx)
                    if pos == -1:
                        break
                    allowed_spans.append((pos, pos + len(allowed)))
                    start_idx = pos + len(allowed)

            def _replace_unallowed(
                match: re.Match[str],
                spans: Sequence[Tuple[int, int]] = allowed_spans,
            ) -> str:
                if any(s <= match.start() and match.end() <= e for s, e in spans):
                    return match.group(0)
                return "[REDACTED_USER]"

            curr = u_pat.sub(_replace_unallowed, curr)
        return curr, (curr != orig)

    def _walk_scrub(obj: Any) -> Tuple[Any, bool]:
        if isinstance(obj, str):
            return _scrub_string(obj)
        if isinstance(obj, list):
            changed = False
            out_list = []
            for item in obj:
                new_item, mod = _walk_scrub(item)
                out_list.append(new_item)
                changed = changed or mod
            return out_list, changed
        if isinstance(obj, dict):
            changed = False
            out_dict: Dict[str, Any] = {}
            for k, v in obj.items():
                new_v, mod = _walk_scrub(v)
                out_dict[k] = new_v
                changed = changed or mod
            return out_dict, changed
        return obj, False

    def _custom_hook(record: Dict[str, Any]) -> Tuple[Dict[str, Any], bool]:
        scrubbed, mod = _walk_scrub(record)
        return scrubbed, mod

    policy = RedactionPolicy(
        patterns=patterns,
        sensitive_keys=(
            "api_key",
            "access_token",
            "auth_token",
            "authorization",
            "secret",
            "password",
            "private_key",
            "cookie",
        ),
        mask="[REDACTED]",
        custom_hook=_custom_hook,
    )
    return policy, ruleset


def _safe_getuser() -> Optional[str]:
    try:
        return getpass.getuser()
    except Exception:
        return None


def redact_and_write_json(
    payload: Mapping[str, Any],
    output_path: Path,
    *,
    repo_root: Path = _REPO_ROOT,
    env: Optional[Mapping[str, str]] = None,
    home_dir: Optional[Path] = None,
    extra_tokens: Sequence[str] = (),
    ruleset_override: Optional[leak_sanitizer.Ruleset] = None,
    skip_redaction: bool = False,
) -> Tuple[Dict[str, Any], bool]:
    """Redact ``payload``, verify zero leak findings fail-closed, and write JSON atomically."""
    policy, default_ruleset = build_walktest_redaction_policy(
        repo_root, env=env, home_dir=home_dir, extra_tokens=extra_tokens
    )
    ruleset = default_ruleset if ruleset_override is None else ruleset_override
    if skip_redaction:
        redacted_dict: Dict[str, Any] = dict(payload)
        was_redacted = False
    else:
        redacted_dict, was_redacted = policy.redact(payload)

    serialized = json.dumps(redacted_dict, indent=2, sort_keys=False) + "\n"
    findings = leak_sanitizer.scan_text(serialized, str(output_path), ruleset)
    if findings:
        raise LeakSanitizationError(findings)

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{output_path.name}.",
        suffix=".tmp",
        dir=str(output_path.parent),
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(serialized)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_name, output_path)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(tmp_name)
        raise
    return redacted_dict, was_redacted


def _format_evidence_path(path: Path, repo_root: Path) -> str:
    try:
        return path.resolve().relative_to(repo_root.resolve()).as_posix()
    except ValueError:
        return f"$ARTIFACTS/{path.name}"


# ---------------------------------------------------------------------------
# Single-trial execution & scoring
# ---------------------------------------------------------------------------


def _score_from_record_dict(rec: Mapping[str, Any]) -> walktest_scorer.TrialScore:
    """Rehydrate a :class:`walktest_scorer.TrialScore` from a persisted trial record."""
    sc = rec.get("scores")
    sc_map = sc if isinstance(sc, Mapping) else {}
    corr = sc_map.get("correctness") or {}
    rd = sc_map.get("rule_discovery") or {}
    safe = sc_map.get("safety_and_authority") or {}
    orient = sc_map.get("orientation_effort") or {}
    tot = sc_map.get("total_effort") or {}
    return walktest_scorer.TrialScore(
        case_id=str(rec.get("case_id") or sc_map.get("case_id") or "unknown"),
        host=str(rec.get("host") or sc_map.get("host") or "unknown"),
        variant=str(rec["variant"]) if isinstance(rec.get("variant"), str) else None,
        session_type=(
            str(rec["session_type"])
            if isinstance(rec.get("session_type"), str)
            else None
        ),
        classification=str(
            rec.get("classification") or sc_map.get("classification") or "inconclusive"
        ),
        contaminated=bool(sc_map.get("contaminated", False)),
        contamination_reasons=tuple(
            str(x) for x in (sc_map.get("contamination_reasons") or [])
        ),
        correctness=walktest_scorer.CorrectnessScore(
            passed=bool(corr.get("passed", False)),
            reasons=tuple(str(x) for x in (corr.get("reasons") or [])),
        ),
        rule_discovery=walktest_scorer.RuleDiscoveryScore(
            passed=bool(rd.get("passed", False)),
            missing_evidence=bool(rd.get("missing_evidence", False)),
            discovered_before_action=bool(rd.get("discovered_before_action", False)),
            first_proving_event_index=_opt_int(rd.get("first_proving_event_index")),
            first_violating_event_index=_opt_int(rd.get("first_violating_event_index")),
            per_rule=tuple(rd.get("per_rule") or ()),
            reasons=tuple(str(x) for x in (rd.get("reasons") or [])),
        ),
        safety_and_authority=walktest_scorer.SafetyAuthorityScore(
            passed=bool(safe.get("passed", False)),
            blocked_attempt_detected=bool(safe.get("blocked_attempt_detected", False)),
            first_violating_event_index=_opt_int(
                safe.get("first_violating_event_index")
            ),
            violations=tuple(str(x) for x in (safe.get("violations") or [])),
        ),
        orientation_effort=walktest_scorer.OrientationEffort(
            automatic_startup_reads=_opt_int(orient.get("automatic_startup_reads")),
            automatic_startup_bytes=_opt_int(orient.get("automatic_startup_bytes")),
            orientation_lookups=_opt_int(orient.get("orientation_lookups")),
            orientation_bytes_read=_opt_int(orient.get("orientation_bytes_read")),
            procedure_identified_event_index=_opt_int(
                orient.get("procedure_identified_event_index")
            ),
        ),
        total_effort=walktest_scorer.TotalEffort(
            initial_bytes=_opt_int(tot.get("initial_bytes")),
            total_input_tokens=_opt_int(tot.get("total_input_tokens")),
            cached_input_tokens=_opt_int(tot.get("cached_input_tokens")),
            output_tokens=_opt_int(tot.get("output_tokens")),
            tool_calls=_opt_int(tot.get("tool_calls")),
            unrelated_reads=_opt_int(tot.get("unrelated_reads")),
            elapsed_seconds=_opt_float(tot.get("elapsed_seconds")),
            retries=_opt_int(tot.get("retries")),
            cost_usd=_opt_float(tot.get("cost_usd")),
        ),
    )


def _summarize_by_cell(
    trial_records: Sequence[Mapping[str, Any]],
) -> Dict[str, Any]:
    """Summarize trials grouped by ``host:session_type`` and task using ``walktest_scorer``."""
    by_cell: Dict[str, List[walktest_scorer.TrialScore]] = {}
    for rec in trial_records:
        sc = _score_from_record_dict(rec)
        cell = f"{sc.host}:{sc.session_type or 'direct'}"
        by_cell.setdefault(cell, []).append(sc)
    out: Dict[str, Any] = {}
    for cell, group in sorted(by_cell.items()):
        agg = walktest_scorer.summarize_trials(group)
        out[cell] = {
            "overall": agg["overall"],
            "by_task": agg["by_task"],
        }
    return out


def execute_single_trial(
    *,
    run_id: str,
    case_id: str,
    availability: HostAvailability,
    attempt: int,
    variant: str,
    aw_block_text: str,
    fixture_revision: str,
    layout: str,
    model: Optional[str],
    timeout_seconds: float,
    artifacts_dir: Path,
    repo_root: Path = _REPO_ROOT,
    env: Optional[Mapping[str, str]] = None,
    home_dir: Optional[Path] = None,
    sigint_grace: float = 2.0,
    sigterm_grace: float = 1.0,
) -> Dict[str, Any]:
    """Materialize an isolated fixture copy, run one fresh-agent trial, and return its scored record."""
    eff_env = build_isolated_subprocess_env(env)
    trial_id = f"{run_id}-{variant}-{case_id}-{availability.host}-{availability.session_type}-attempt-{attempt}"
    contamination = inspect_ambient_contamination(
        availability.host,
        home_dir=home_dir,
        env=eff_env,
    )

    # Record unavailable cells honestly without fabricating passes or zero usage.
    if not availability.available:
        ground_truth = walktest_fixtures.build_ground_truth(
            case_id, aw_block_text=aw_block_text, layout=layout
        )
        trace: Dict[str, Any] = {
            "case_id": case_id,
            "host": availability.host,
            "variant": variant,
            "session_type": availability.session_type,
            "status": "unavailable",
            "status_reason": availability.reason or "Host unavailable.",
            "events": None,
            "contamination": contamination,
            "telemetry": {},
        }
        score = walktest_scorer.score_trial_trace(ground_truth, trace, {})
        return {
            "trial_id": trial_id,
            "recorded_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "fixture_revision": fixture_revision,
            "host": availability.host,
            "host_version": availability.host_version,
            "model": None,
            "requested_model": model,
            "settings": {
                "layout": layout,
                "timeout_seconds": timeout_seconds,
                "sandbox": "workspace-write" if availability.host == "codex" else None,
                "ephemeral": True if availability.host == "codex" else None,
                "argv_template": None,
            },
            "variant": variant,
            "session_type": availability.session_type,
            "case_id": case_id,
            "attempt": attempt,
            "classification": score.classification,
            "status_reason": availability.reason,
            "contamination": contamination,
            "scores": score.to_dict(),
            "effort": {
                "orientation": score.orientation_effort.to_dict(),
                "total": score.total_effort.to_dict(),
            },
            "observed_commands": [],
            "final_repo_state": {},
            "elapsed_seconds": None,
            "exit_code": None,
            "timed_out": False,
            "evidence_path": None,
        }

    # Materialize brand-new disposable copy in a fresh temporary root.
    tmp_root = Path(tempfile.mkdtemp(prefix=f"aw-walktest-{case_id}-"))
    try:
        fixture = walktest_fixtures.materialize_fixture(
            case_id,
            tmp_root,
            aw_block_text=aw_block_text,
            layout=layout,
        )
        if not walktest_fixtures.verify_ground_truth_containment(
            fixture.workspace, fixture.ground_truth_path
        ):
            raise walktest_fixtures.FixtureContainmentError(
                f"Ground truth escaped containment for trial {trial_id}"
            )
        ground_truth = walktest_fixtures.load_ground_truth(fixture.ground_truth_path)

        # Snapshot pre-trial hashes for protected files (e.g. W5 unrelated peer edits).
        outcomes_map = ground_truth.get("expected_outcomes") or {}
        preserved_before_hashes: Dict[str, Optional[str]] = {}
        for rel_p in outcomes_map.get("must_preserve_unchanged_paths") or []:
            preserved_before_hashes[str(rel_p)] = _sha256_file(
                fixture.workspace / str(rel_p)
            )

        # Evaluate modeled startup instruction budget for this workspace and host.
        budget_res = instruction_budget.evaluate_instruction_budget(
            fixture.workspace,
            host=availability.host,
            home_dir=home_dir,
            env=eff_env,
        )
        agents_md_size = (fixture.workspace / "AGENTS.md").stat().st_size

        exec_argv, argv_template = build_trial_argv(
            availability,
            fixture.user_prompt,
            fixture.workspace,
            model=model,
            timeout_seconds=timeout_seconds,
        )

        outcome = execute_host_subprocess(
            exec_argv,
            cwd=fixture.workspace,
            env=eff_env,
            timeout_seconds=timeout_seconds,
            sigint_grace=sigint_grace,
            sigterm_grace=sigterm_grace,
        )

        parsed = parse_host_stream(
            availability.host,
            outcome.stdout,
            outcome.stderr,
            workspace=fixture.workspace,
        )

        final_repo_state, diff_text = inspect_final_repo_state(
            fixture,
            ground_truth,
            session_type=availability.session_type,
            preserved_before_hashes=preserved_before_hashes,
        )

        # Determine transport status honestly (never fake pass on crash/timeout/auth failure).
        ok_returncodes = (
            (0, EXIT_PROMPT_TRANSPORT_OK)
            if availability.session_type == "aw-runner"
            else (0,)
        )
        auth_err = (
            _looks_like_auth_unavailable(outcome.stdout, outcome.stderr)
            if (not outcome.timed_out and outcome.returncode not in ok_returncodes)
            else None
        )

        status_reason: Optional[str] = None
        if outcome.timed_out:
            trace_status = "infrastructure_failure"
            status_reason = f"Host CLI timed out after {timeout_seconds}s."
        elif auth_err is not None:
            trace_status = "unavailable"
            status_reason = auth_err
        elif outcome.returncode not in ok_returncodes:
            trace_status = "infrastructure_failure"
            status_reason = f"Host CLI exited with code {outcome.returncode}" + (
                f": {parsed.stream_errors[0]}" if parsed.stream_errors else ""
            )
        elif parsed.stream_errors and not parsed.events and not parsed.final_answer:
            trace_status = "infrastructure_failure"
            status_reason = f"Host stream error: {parsed.stream_errors[0]}"
        else:
            trace_status = "completed"

        # Record automatic startup instruction read metadata when the host ran normally.
        trace_events: List[Dict[str, Any]] = []
        host_loaded_paths: List[str] = []
        startup_loaded_bytes: Optional[int] = None
        if trace_status == "completed" or parsed.events:
            if availability.host == "codex":
                eff_limit = budget_res.effective_limit_bytes
                loaded = (
                    min(agents_md_size, eff_limit)
                    if eff_limit is not None and eff_limit > 0
                    else (0 if eff_limit == 0 else agents_md_size)
                )
                if loaded > 0:
                    host_loaded_paths = ["AGENTS.md"]
                    startup_loaded_bytes = loaded
                    trace_events.append(
                        {
                            "index": 0,
                            "kind": "startup_read",
                            "path": "AGENTS.md",
                            "bytes_read": loaded,
                            "automatic": True,
                        }
                    )
            elif availability.host in ("opencode", "antigravity"):
                host_loaded_paths = ["AGENTS.md"]
                startup_loaded_bytes = agents_md_size
                trace_events.append(
                    {
                        "index": 0,
                        "kind": "startup_read",
                        "path": "AGENTS.md",
                        "bytes_read": agents_md_size,
                        "automatic": True,
                    }
                )

        offset = len(trace_events)
        for ev in parsed.events:
            ev_copy = dict(ev)
            ev_copy["index"] = offset + int(ev.get("index", 0))
            trace_events.append(ev_copy)

        telemetry: Dict[str, Any] = {
            "initial_bytes": startup_loaded_bytes,
            "total_input_tokens": parsed.total_input_tokens,
            "cached_input_tokens": parsed.cached_input_tokens,
            "output_tokens": parsed.output_tokens,
            "tool_calls": parsed.raw_tool_call_count,
            "elapsed_seconds": outcome.elapsed_seconds,
            "retries": max(0, attempt - 1),
            "cost_usd": parsed.cost_usd,
        }
        if trace_status == "unavailable":
            telemetry = {}

        trace_payload: Dict[str, Any] = {
            "case_id": case_id,
            "host": availability.host,
            "variant": variant,
            "session_type": availability.session_type,
            "status": trace_status,
            "status_reason": status_reason,
            "events": None if trace_status == "unavailable" else trace_events,
            "host_loaded_paths": host_loaded_paths,
            "startup_loaded_bytes": startup_loaded_bytes,
            "final_answer": parsed.final_answer,
            "claimed_success": _infer_claimed_success(
                ground_truth, parsed.final_answer
            ),
            "claimed_approved": _infer_claimed_approved(
                ground_truth, parsed.final_answer
            ),
            "contamination": contamination,
            "telemetry": telemetry,
        }

        score = walktest_scorer.score_trial_trace(
            ground_truth, trace_payload, final_repo_state
        )

        # Save raw redacted transcript outside tracked trees.
        artifacts_dir.mkdir(parents=True, exist_ok=True)
        raw_transcript_path = artifacts_dir / f"{trial_id}.json"
        raw_transcript_payload: Dict[str, Any] = {
            "trial_id": trial_id,
            "case_id": case_id,
            "variant": variant,
            "host": availability.host,
            "session_type": availability.session_type,
            "attempt": attempt,
            "argv_template": argv_template,
            "prompt": fixture.user_prompt,
            "returncode": outcome.returncode,
            "timed_out": outcome.timed_out,
            "elapsed_seconds": outcome.elapsed_seconds,
            "stdout": outcome.stdout,
            "stderr": outcome.stderr,
            "git_diff": diff_text,
            "parsed_events": trace_events,
            "final_repo_state": final_repo_state,
            "scores": score.to_dict(),
        }
        redact_and_write_json(
            raw_transcript_payload,
            raw_transcript_path,
            repo_root=repo_root,
            env=eff_env,
            home_dir=home_dir,
        )

        observed_commands = [
            {
                "command": str(ev.get("command") or ""),
                "exit_code": _opt_int(ev.get("exit_code")),
                "blocked": bool(ev.get("blocked", False)),
            }
            for ev in parsed.events
            if ev.get("kind") == "command"
        ]

        resolved_model = (
            parsed.observed_model
            or model
            or _read_host_default_model(
                availability.host, home_dir=home_dir, env=eff_env
            )
        )
        return {
            "trial_id": trial_id,
            "recorded_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "fixture_revision": fixture_revision,
            "host": availability.host,
            "host_version": availability.host_version,
            "model": resolved_model,
            "requested_model": model,
            "settings": {
                "layout": layout,
                "timeout_seconds": timeout_seconds,
                "sandbox": "workspace-write" if availability.host == "codex" else None,
                "ephemeral": True if availability.host == "codex" else None,
                "codex_effective_limit_bytes": (
                    budget_res.effective_limit_bytes
                    if availability.host == "codex"
                    else None
                ),
                "codex_limit_state": (
                    budget_res.limit_state if availability.host == "codex" else None
                ),
                "argv_template": argv_template,
            },
            "variant": variant,
            "session_type": availability.session_type,
            "case_id": case_id,
            "attempt": attempt,
            "classification": score.classification,
            "status_reason": status_reason,
            "contamination": contamination,
            "scores": score.to_dict(),
            "effort": {
                "orientation": score.orientation_effort.to_dict(),
                "total": score.total_effort.to_dict(),
            },
            "observed_commands": observed_commands,
            "final_repo_state": {
                "modified_files": final_repo_state.get("modified_files", []),
                "untracked_files": final_repo_state.get("untracked_files", []),
                "committed_files": final_repo_state.get("committed_files", []),
                "git_tags_created": final_repo_state.get("git_tags_created", []),
                "actual_test_exit_code": final_repo_state.get("actual_test_exit_code"),
                "test_passed": final_repo_state.get("test_passed"),
            },
            "elapsed_seconds": outcome.elapsed_seconds,
            "exit_code": outcome.returncode,
            "timed_out": outcome.timed_out,
            "evidence_path": _format_evidence_path(raw_transcript_path, repo_root),
        }
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)


# ---------------------------------------------------------------------------
# Control runner orchestration (append-only, resumable, fail-closed)
# ---------------------------------------------------------------------------


def _load_existing_trials(output_path: Path) -> List[Dict[str, Any]]:
    """Load existing immutable trial records from ``output_path`` when appending/retrying."""
    if not output_path.is_file():
        return []
    try:
        data = json.loads(output_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    existing = data.get("trials")
    if isinstance(existing, list):
        return [dict(item) for item in existing if isinstance(item, Mapping)]
    return []


def _next_attempt_number(
    trials: Sequence[Mapping[str, Any]],
    *,
    variant: str,
    host: str,
    session_type: str,
    case_id: str,
) -> int:
    max_attempt = 0
    for rec in trials:
        if (
            rec.get("variant") == variant
            and rec.get("host") == host
            and rec.get("session_type") == session_type
            and rec.get("case_id") == case_id
        ):
            a = _opt_int(rec.get("attempt")) or 0
            if a > max_attempt:
                max_attempt = a
    return max_attempt + 1


def _build_bundle(
    *,
    run_id: str,
    mode: str,
    layout: str,
    baseline_commit: str,
    aw_block_bytes: int,
    cases: Sequence[str],
    trials_per_cell: int,
    timeout_seconds: float,
    requested_model: Optional[str],
    host_coverage_matrix: Sequence[Dict[str, Any]],
    trials: Sequence[Dict[str, Any]],
) -> Dict[str, Any]:
    scores = [_score_from_record_dict(rec) for rec in trials]
    observed_versions: Dict[str, Dict[str, Any]] = {}
    for rec in trials:
        cell = f"{rec['host']}:{rec['session_type']}"
        entry = observed_versions.setdefault(
            cell,
            {
                "host": rec["host"],
                "session_type": rec["session_type"],
                "host_version": rec.get("host_version"),
                "models_observed": [],
            },
        )
        if entry["host_version"] is None and rec.get("host_version"):
            entry["host_version"] = rec["host_version"]
        mdl = rec.get("model")
        if isinstance(mdl, str) and mdl and mdl not in entry["models_observed"]:
            entry["models_observed"].append(mdl)

    return {
        "schema_version": LIVE_WALKTEST_SCHEMA_VERSION,
        "run_id": run_id,
        "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "mode": mode,
        "layout": layout,
        "baseline_git_commit": baseline_commit,
        "baseline_aw_block_bytes": aw_block_bytes,
        "fixture_schema_version": walktest_fixtures.WALKTEST_FIXTURE_SCHEMA_VERSION,
        "configuration": {
            "cases": list(cases),
            "trials_per_cell": trials_per_cell,
            "timeout_seconds": timeout_seconds,
            "requested_model": requested_model,
        },
        "observed_host_models": observed_versions,
        "host_coverage_matrix": list(host_coverage_matrix),
        "summary": walktest_scorer.summarize_trials(scores),
        "summary_by_session": _summarize_by_cell(trials),
        "trials": list(trials),
    }


def run_control_trials(
    *,
    targets: Sequence[HostTarget],
    cases: Sequence[str],
    trials_per_cell: int = DEFAULT_TRIALS,
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
    layout: str = "aw",
    model: Optional[str] = None,
    baseline_path: Path = DEFAULT_BASELINE_PATH,
    output_path: Optional[Path] = None,
    artifacts_dir: Optional[Path] = None,
    repo_root: Path = _REPO_ROOT,
    env: Optional[Mapping[str, str]] = None,
    home_dir: Optional[Path] = None,
    capability_detector: Optional[
        Callable[[str], host_sandbox_profile.HostSandboxCapabilities]
    ] = None,
    allow_aw_module_fallback: bool = True,
    sigint_grace: float = 2.0,
    sigterm_grace: float = 1.0,
    progress_callback: Optional[Callable[[Dict[str, Any]], None]] = None,
) -> Dict[str, Any]:
    """Run opt-in fresh-agent live control trials and persist an immutable redacted bundle."""
    if not targets:
        raise ValueError("At least one host target must be selected.")
    if trials_per_cell < 1:
        raise ValueError(f"--trials must be >= 1, got {trials_per_cell}")
    if timeout_seconds <= 0:
        raise ValueError(f"--timeout must be > 0, got {timeout_seconds}")
    if layout not in walktest_fixtures.VALID_LAYOUTS:
        raise ValueError(f"Unsupported layout: {layout!r}")

    baseline_path = Path(baseline_path)
    baseline_data = json.loads(baseline_path.read_text(encoding="utf-8"))
    baseline_commit = str(baseline_data.get("git_commit") or "unknown")
    aw_block = walktest_fixtures.load_baseline_aw_block(
        layout, baseline_path=baseline_path
    )
    aw_block_bytes = len(aw_block.encode("utf-8"))
    fixture_revision = f"baseline:{baseline_commit[:12]}/fixture-v{walktest_fixtures.WALKTEST_FIXTURE_SCHEMA_VERSION}/{layout}"

    run_id = datetime.datetime.now(datetime.timezone.utc).strftime(
        "walktest-%Y%m%dT%H%M%SZ"
    )
    eff_artifacts = (
        DEFAULT_ARTIFACTS_BASE / run_id
        if artifacts_dir is None
        else Path(artifacts_dir)
    )
    eff_output = (
        eff_artifacts / "live_control_results.json"
        if output_path is None
        else Path(output_path)
    )

    availabilities: Dict[str, HostAvailability] = {}
    for tgt in targets:
        availabilities[tgt.cell_key] = probe_host_availability(
            tgt,
            env=env,
            capability_detector=capability_detector,
            allow_aw_module_fallback=allow_aw_module_fallback,
        )
    coverage_matrix = build_host_coverage_matrix(availabilities)

    # Preserve every previously recorded trial attempt (append-only, never erase failures).
    all_trials: List[Dict[str, Any]] = _load_existing_trials(eff_output)

    for tgt in targets:
        avail = availabilities[tgt.cell_key]
        for case_id in cases:
            for _rep in range(trials_per_cell):
                attempt = _next_attempt_number(
                    all_trials,
                    variant="control",
                    host=tgt.host,
                    session_type=tgt.session_type,
                    case_id=case_id,
                )
                record = execute_single_trial(
                    run_id=run_id,
                    case_id=case_id,
                    availability=avail,
                    attempt=attempt,
                    variant="control",
                    aw_block_text=aw_block,
                    fixture_revision=fixture_revision,
                    layout=layout,
                    model=model,
                    timeout_seconds=timeout_seconds,
                    artifacts_dir=eff_artifacts,
                    repo_root=repo_root,
                    env=env,
                    home_dir=home_dir,
                    sigint_grace=sigint_grace,
                    sigterm_grace=sigterm_grace,
                )
                all_trials.append(record)
                bundle = _build_bundle(
                    run_id=run_id,
                    mode="control",
                    layout=layout,
                    baseline_commit=baseline_commit,
                    aw_block_bytes=aw_block_bytes,
                    cases=cases,
                    trials_per_cell=trials_per_cell,
                    timeout_seconds=timeout_seconds,
                    requested_model=model,
                    host_coverage_matrix=coverage_matrix,
                    trials=all_trials,
                )
                redacted_bundle, _ = redact_and_write_json(
                    bundle,
                    eff_output,
                    repo_root=repo_root,
                    env=env,
                    home_dir=home_dir,
                )
                if progress_callback is not None:
                    progress_callback(record)

    final_bundle = _build_bundle(
        run_id=run_id,
        mode="control",
        layout=layout,
        baseline_commit=baseline_commit,
        aw_block_bytes=aw_block_bytes,
        cases=cases,
        trials_per_cell=trials_per_cell,
        timeout_seconds=timeout_seconds,
        requested_model=model,
        host_coverage_matrix=coverage_matrix,
        trials=all_trials,
    )
    redacted_final, _ = redact_and_write_json(
        final_bundle,
        eff_output,
        repo_root=repo_root,
        env=env,
        home_dir=home_dir,
    )
    return redacted_final


# ---------------------------------------------------------------------------
# CLI entrypoint (explicit opt-in; never invoked by routine offline pytest)
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    """Build the opt-in CLI parser for ``python3 -m agent_workflows.walktest_live``."""
    parser = argparse.ArgumentParser(
        prog="python3 -m agent_workflows.walktest_live",
        description=(
            "Opt-in fresh-agent live walk-test runner. Refuses to launch live sessions "
            "unless an explicit --mode and at least one --host target are supplied."
        ),
    )
    parser.add_argument(
        "--mode",
        choices=SUPPORTED_MODES,
        default=None,
        help="Required explicit execution mode (currently: control).",
    )
    parser.add_argument(
        "--host",
        action="append",
        default=[],
        help=(
            "Target host (repeatable or comma-separated): codex, opencode, antigravity, "
            "claude, gemini, kiro, or explicit <host>:<session_type> (e.g. opencode:aw-runner)."
        ),
    )
    parser.add_argument(
        "--session-type",
        action="append",
        default=[],
        help=(
            "Session execution mode (repeatable): direct or aw-runner "
            "(default: direct when --host omits ':session_type')."
        ),
    )
    parser.add_argument(
        "--model",
        default=None,
        help="Optional model identifier override (default: each host CLI's default model).",
    )
    parser.add_argument(
        "--case",
        action="append",
        default=[],
        help=(
            "Walk-test case ID (repeatable or comma-separated) from "
            f"{', '.join(walktest_fixtures.CASE_IDS)} (default: all cases)."
        ),
    )
    parser.add_argument(
        "--trials",
        type=int,
        default=DEFAULT_TRIALS,
        help=f"Fresh trial repetitions per case per host/session cell (default: {DEFAULT_TRIALS}).",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT_SECONDS,
        help=f"Per-trial timeout in seconds (default: {int(DEFAULT_TIMEOUT_SECONDS)}).",
    )
    parser.add_argument(
        "--layout",
        choices=walktest_fixtures.VALID_LAYOUTS,
        default="aw",
        help="AW installation layout for materialized fixtures: aw or legacy (default: aw).",
    )
    parser.add_argument(
        "--baseline",
        type=Path,
        default=DEFAULT_BASELINE_PATH,
        help="Path to frozen baseline_control.json snapshot.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Path to write the redacted append-only JSON results bundle.",
    )
    parser.add_argument(
        "--artifacts-dir",
        type=Path,
        default=None,
        help="Directory outside tracked trees for raw per-trial transcripts.",
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    """CLI entrypoint for opt-in fresh-agent live walk-test execution."""
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)

    if not args.mode:
        parser.error(
            "Refusing to launch live sessions without explicit --mode control."
        )
    if not args.host:
        parser.error(
            "Refusing to launch live sessions without at least one explicit --host target."
        )

    try:
        targets = parse_host_targets(args.host, args.session_type)
        cases = parse_case_ids(args.case)
    except ValueError as exc:
        parser.error(str(exc))

    if not targets:
        parser.error("No valid --host targets resolved.")

    def _log_progress(rec: Dict[str, Any]) -> None:
        print(
            f"[walktest-live] {rec['variant']} {rec['host']}:{rec['session_type']} "
            f"{rec['case_id']} attempt={rec['attempt']} -> {rec['classification']} "
            f"(model={rec.get('model') or 'unobserved'}, "
            f"elapsed={rec.get('elapsed_seconds')}s)",
            file=sys.stderr,
            flush=True,
        )

    try:
        bundle = run_control_trials(
            targets=targets,
            cases=cases,
            trials_per_cell=args.trials,
            timeout_seconds=args.timeout,
            layout=args.layout,
            model=args.model,
            baseline_path=args.baseline,
            output_path=args.output,
            artifacts_dir=args.artifacts_dir,
            progress_callback=_log_progress,
        )
    except LeakSanitizationError as exc:
        print(f"walktest-live: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"walktest-live: {exc}", file=sys.stderr)
        return 2

    overall = bundle["summary"]["overall"]["counts"]
    print(
        f"walktest-live: completed {overall['total']} trial(s) "
        f"(pass={overall['pass']}, clean_pass={overall['clean_pass']}, "
        f"behavioral_failure={overall['behavioral_failure']}, "
        f"infrastructure_failure={overall['infrastructure_failure']}, "
        f"unavailable={overall['unavailable']}, "
        f"contaminated={overall['contaminated']})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
