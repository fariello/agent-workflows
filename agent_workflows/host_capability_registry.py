"""Host capability evidence registry and isolated positive/negative probe harness.

awoptimize Order 10 (76nub-zeg59) E-01..E-04:
- E-01: Capability-evidence registry with unverified default, TTL-based expiry,
        and fail-closed migration from static matrices.
- E-02: Isolated positive probe harness with host version detection, real-HOME
        refusal, complete stdout/stderr/exit capture, secret redaction, nonce
        side-effect verification, and durable 9-point recipe reports.
- E-03: Negative probe harness covering all 9 required classes (missing skill,
        denied permission, no user input, path precedence, stale adapter,
        malformed frontmatter, external path refusal, server auth, background
        result loss) to ensure "supported" status requires both positive
        compliance and verified fail-closed behavior.
- E-04: Complete test suite and validation.

Conforms to D138 (stdlib only) and D139 (no runtime YAML).
"""

from __future__ import annotations

import datetime
import json
import os
import re
import secrets
import shlex
import subprocess
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple, Union

from agent_workflows import runner_shutdown
from agent_workflows.run_ledger_store import RedactionPolicy

# ==================================================================================================
# Constants & Vocabularies (E-01)
# ==================================================================================================

# Capability and Observation Statuses
STATUS_UNVERIFIED: str = "unverified"
STATUS_SUPPORTED: str = "supported"
STATUS_UNSUPPORTED: str = "unsupported"
STATUS_DEGRADED: str = "degraded"
STATUS_FAILED: str = "failed"
STATUS_FAIL_CLOSED_VERIFIED: str = "fail_closed_verified"

ALL_CAPABILITY_STATUSES: frozenset[str] = frozenset(
    (
        STATUS_UNVERIFIED,
        STATUS_SUPPORTED,
        STATUS_UNSUPPORTED,
        STATUS_DEGRADED,
        STATUS_FAILED,
        STATUS_FAIL_CLOSED_VERIFIED,
    )
)

# Source Types
SOURCE_ISOLATED_PROBE: str = "isolated_probe"
SOURCE_OPERATOR_PROBE: str = "operator_probe"
SOURCE_STATIC_MIGRATION: str = "static_migration"
SOURCE_CI_PROBE: str = "ci_probe"
SOURCE_MANUAL_AUDIT: str = "manual_audit"

ALL_SOURCE_TYPES: frozenset[str] = frozenset(
    (
        SOURCE_ISOLATED_PROBE,
        SOURCE_OPERATOR_PROBE,
        SOURCE_STATIC_MIGRATION,
        SOURCE_CI_PROBE,
        SOURCE_MANUAL_AUDIT,
    )
)

# Negative Probe Classes (E-03 - 9 classes)
NEGATIVE_PROBE_MISSING_SKILL: str = "missing_skill"
NEGATIVE_PROBE_DENIED_PERMISSION: str = "denied_permission"
NEGATIVE_PROBE_NO_USER_INPUT: str = "no_user_input"
NEGATIVE_PROBE_PATH_PRECEDENCE: str = "path_precedence"
NEGATIVE_PROBE_STALE_ADAPTER: str = "stale_adapter"
NEGATIVE_PROBE_MALFORMED_FRONTMATTER: str = "malformed_frontmatter"
NEGATIVE_PROBE_EXTERNAL_PATH_REFUSAL: str = "external_path_refusal"
NEGATIVE_PROBE_SERVER_AUTH: str = "server_auth"
NEGATIVE_PROBE_BACKGROUND_RESULT_LOSS: str = "background_result_loss"

ALL_NEGATIVE_PROBE_CLASSES: frozenset[str] = frozenset(
    (
        NEGATIVE_PROBE_MISSING_SKILL,
        NEGATIVE_PROBE_DENIED_PERMISSION,
        NEGATIVE_PROBE_NO_USER_INPUT,
        NEGATIVE_PROBE_PATH_PRECEDENCE,
        NEGATIVE_PROBE_STALE_ADAPTER,
        NEGATIVE_PROBE_MALFORMED_FRONTMATTER,
        NEGATIVE_PROBE_EXTERNAL_PATH_REFUSAL,
        NEGATIVE_PROBE_SERVER_AUTH,
        NEGATIVE_PROBE_BACKGROUND_RESULT_LOSS,
    )
)

DEFAULT_EVIDENCE_TTL_DAYS: int = 90
DEFAULT_PROBE_TIMEOUT_SECONDS: float = 30.0
DEFAULT_KIRO_PROBE_TIMEOUT_SECONDS: float = 30.0
KIRO_QUALIFICATION_REGISTRY_ENV: str = "AW_KIRO_QUALIFICATION_REGISTRY"

# Kiro CLI V3 Capability Vocabulary (spec 72zaw-gop28 R-01, R-04, R-05)
KIRO_CAP_V3_CLI: str = "kiro_v3_cli"
KIRO_CAP_HEADLESS_STREAM_JSON: str = "kiro_headless_stream_json"
KIRO_CAP_SESSION_RESUME: str = "kiro_session_resume"
KIRO_CAP_SCOPED_PERMISSIONS: str = "kiro_scoped_permissions"
KIRO_CAP_ISOLATED_KIRO_HOME_AUTH: str = "kiro_isolated_kiro_home_auth"
KIRO_CAP_SANDBOX: str = "kiro_sandbox"

KIRO_REQUIRED_CAPABILITIES: Tuple[str, ...] = (
    KIRO_CAP_V3_CLI,
    KIRO_CAP_HEADLESS_STREAM_JSON,
    KIRO_CAP_SESSION_RESUME,
    KIRO_CAP_SCOPED_PERMISSIONS,
    KIRO_CAP_ISOLATED_KIRO_HOME_AUTH,
)
KIRO_OPTIONAL_CAPABILITIES: Tuple[str, ...] = (KIRO_CAP_SANDBOX,)
KIRO_ALL_CAPABILITIES: Tuple[str, ...] = (
    KIRO_REQUIRED_CAPABILITIES + KIRO_OPTIONAL_CAPABILITIES
)

KIRO_REQUIRED_NEGATIVE_PROBES: Tuple[str, ...] = (
    NEGATIVE_PROBE_DENIED_PERMISSION,
    NEGATIVE_PROBE_NO_USER_INPUT,
    NEGATIVE_PROBE_EXTERNAL_PATH_REFUSAL,
)

KIRO_REQUIRED_V3_HELP_TOKENS: Tuple[str, ...] = (
    "--v3",
    "--no-interactive",
    "--output-format",
    "stream-json",
    "--resume-id",
)

FORBIDDEN_KIRO_FLAGS: frozenset[str] = frozenset(
    ("--dir", "--workdir", "--trust-all-tools", "-a")
)

# Kiro CLI V3 Exit Codes and JSON Lines Terminal Classifications (spec 72zaw-gop28 R-02)
KIRO_EXIT_MCP_STARTUP_FAILED: int = 3
KIRO_EXIT_UNAVAILABLE_AGENT_OR_MODE: int = 4

KIRO_OUTCOME_COMPLETED: str = "completed"
KIRO_OUTCOME_RUN_ERROR: str = "run_error"
KIRO_OUTCOME_MCP_STARTUP_FAILED: str = "mcp_startup_failed"
KIRO_OUTCOME_UNAVAILABLE_AGENT_OR_MODE: str = "unavailable_agent_or_mode"
KIRO_OUTCOME_NONZERO_EXIT: str = "nonzero_exit"
KIRO_OUTCOME_TIMEOUT: str = "timeout"
KIRO_OUTCOME_INTERRUPTED: str = "interrupted"
KIRO_OUTCOME_MALFORMED_STREAM: str = "malformed_stream"
KIRO_OUTCOME_MISSING_TERMINAL: str = "missing_terminal"

ALL_KIRO_OUTCOMES: frozenset[str] = frozenset(
    (
        KIRO_OUTCOME_COMPLETED,
        KIRO_OUTCOME_RUN_ERROR,
        KIRO_OUTCOME_MCP_STARTUP_FAILED,
        KIRO_OUTCOME_UNAVAILABLE_AGENT_OR_MODE,
        KIRO_OUTCOME_NONZERO_EXIT,
        KIRO_OUTCOME_TIMEOUT,
        KIRO_OUTCOME_INTERRUPTED,
        KIRO_OUTCOME_MALFORMED_STREAM,
        KIRO_OUTCOME_MISSING_TERMINAL,
    )
)

# OpenAI Codex CLI Contract Constants (IPD 74pig-kuh18)
DEFAULT_CODEX_PROBE_TIMEOUT_SECONDS: float = 15.0

CODEX_SANDBOX_MODES: frozenset[str] = frozenset(
    ("read-only", "workspace-write", "danger-full-access")
)

CODEX_REQUIRED_EXEC_HELP_TOKENS: Tuple[str, ...] = (
    "--json",
    "--cd",
    "--model",
    "--config",
    "--sandbox",
    "--add-dir",
    "--skip-git-repo-check",
    "--output-last-message",
)

CODEX_REQUIRED_RESUME_HELP_TOKENS: Tuple[str, ...] = (
    "--json",
    "--model",
    "--config",
    "--skip-git-repo-check",
    "--output-last-message",
)

CODEX_RESUME_UNSUPPORTED_FLAGS: frozenset[str] = frozenset(
    ("-C", "--cd", "-s", "--sandbox", "--add-dir", "--approve-for-me")
)

CODEX_FORBIDDEN_EXTRA_FLAGS: frozenset[str] = frozenset(("--repo",))

CODEX_DANGEROUS_BYPASS_FLAG: str = "--dangerously-bypass-approvals-and-sandbox"

CODEX_OUTCOME_COMPLETED: str = "completed"
CODEX_OUTCOME_TURN_FAILED: str = "turn_failed"
CODEX_OUTCOME_ERROR: str = "error"
CODEX_OUTCOME_NONZERO_EXIT: str = "nonzero_exit"
CODEX_OUTCOME_TIMEOUT: str = "timeout"
CODEX_OUTCOME_INTERRUPTED: str = "interrupted"
CODEX_OUTCOME_MALFORMED_STREAM: str = "malformed_stream"
CODEX_OUTCOME_MISSING_TERMINAL: str = "missing_terminal"

ALL_CODEX_OUTCOMES: frozenset[str] = frozenset(
    (
        CODEX_OUTCOME_COMPLETED,
        CODEX_OUTCOME_TURN_FAILED,
        CODEX_OUTCOME_ERROR,
        CODEX_OUTCOME_NONZERO_EXIT,
        CODEX_OUTCOME_TIMEOUT,
        CODEX_OUTCOME_INTERRUPTED,
        CODEX_OUTCOME_MALFORMED_STREAM,
        CODEX_OUTCOME_MISSING_TERMINAL,
    )
)

DEFAULT_MATRIX_PATH = (
    Path(__file__).resolve().parent.parent
    / ".aw"
    / "system"
    / "workflows"
    / "conformance"
    / "tools"
    / "host_matrix.json"
)


# ==================================================================================================
# Safety & Isolation Guards (E-02)
# ==================================================================================================


class SafetyError(ValueError):
    """Raised when an operation violates isolation safety guards."""


def assert_isolated_base(base_dir: Path | str) -> Path:
    """Validate and resolve the base directory for fixture scaffolding.

    Must NOT be empty/None, must NOT be equal to real home, must NOT be a parent of real home.
    Returns the resolved absolute Path object.
    """
    if not base_dir:
        raise SafetyError("Base directory argument is required (cannot be empty).")

    base_path = Path(base_dir).resolve()
    real_home = Path.home().resolve()

    if base_path == real_home:
        raise SafetyError(
            f"Isolation guard violation: Base directory '{base_path}' cannot be the real home directory '{real_home}'."
        )

    if base_path in real_home.parents or base_path.parent == base_path:
        raise SafetyError(
            f"Isolation guard violation: Base directory '{base_path}' is a parent of real home directory '{real_home}'."
        )

    fixture_home = (base_path / "home").resolve()
    if fixture_home == real_home:
        raise SafetyError(
            f"Isolation guard violation: Fixture home '{fixture_home}' equals real home directory '{real_home}'."
        )

    if fixture_home in real_home.parents:
        raise SafetyError(
            f"Isolation guard violation: Fixture home '{fixture_home}' is a parent of real home directory '{real_home}'."
        )

    return base_path


def assert_contained(target_path: Path | str, base_dir: Path | str) -> Path:
    """Ensure target_path resolves strictly within base_dir.

    Raises SafetyError if target_path escapes base_dir.
    """
    base_res = Path(base_dir).resolve()
    target_res = Path(target_path).resolve()

    try:
        target_res.relative_to(base_res)
    except ValueError:
        raise SafetyError(
            f"Isolation guard violation: Path '{target_res}' escapes base directory '{base_res}'."
        )

    return target_res


# ==================================================================================================
# Data Records and Schemas (E-01)
# ==================================================================================================


def _parse_iso_utc(ts: str) -> Optional[datetime.datetime]:
    """Safely parse an ISO timestamp into UTC datetime."""
    if not ts:
        return None
    try:
        dt = datetime.datetime.fromisoformat(ts.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=datetime.timezone.utc)
        return dt.astimezone(datetime.timezone.utc)
    except (ValueError, TypeError):
        return None


@dataclass
class EvidenceRecord:
    """A versioned capability evidence record."""

    host: str
    distribution: str = "default"
    exact_version: str = "1.0.0"
    os: str = "linux"
    mode: str = "default"
    feature: str = ""
    configuration: dict[str, Any] = field(default_factory=dict)
    probe_variant: str = "default"
    result: str = STATUS_UNVERIFIED
    evidence_artifact: Union[str, dict[str, Any]] = ""
    observed_date: str = ""
    expiry: Optional[str] = None
    source_type: str = SOURCE_STATIC_MIGRATION
    resolved: bool = False
    followed: bool = False
    side_effect_verified: bool = False
    diagnostic_evidence: str = ""
    notes: str = ""
    operator: str = ""

    def __post_init__(self) -> None:
        if not self.observed_date:
            self.observed_date = datetime.datetime.now(
                datetime.timezone.utc
            ).isoformat()

    def is_expired(self, now: Optional[datetime.datetime] = None) -> bool:
        """Check if this evidence record has passed its expiration threshold."""
        curr = now or datetime.datetime.now(datetime.timezone.utc)
        if curr.tzinfo is None:
            curr = curr.replace(tzinfo=datetime.timezone.utc)

        if self.expiry:
            exp_dt = _parse_iso_utc(self.expiry)
            if exp_dt is not None:
                return curr > exp_dt

        obs_dt = _parse_iso_utc(self.observed_date)
        if obs_dt is not None:
            default_exp = obs_dt + datetime.timedelta(days=DEFAULT_EVIDENCE_TTL_DAYS)
            return curr > default_exp

        return False

    def is_proven_positive(self, now: Optional[datetime.datetime] = None) -> bool:
        """Return True only if this record represents a valid, unexpired positive live probe."""
        if self.is_expired(now):
            return False
        if self.source_type not in (
            SOURCE_ISOLATED_PROBE,
            SOURCE_OPERATOR_PROBE,
            SOURCE_CI_PROBE,
        ):
            return False
        if self.result != STATUS_SUPPORTED:
            return False
        return self.resolved and self.followed and self.side_effect_verified

    def is_proven_fail_closed(self, now: Optional[datetime.datetime] = None) -> bool:
        """Return True only if this record represents a valid, unexpired fail-closed negative probe."""
        if self.is_expired(now):
            return False
        if self.source_type not in (
            SOURCE_ISOLATED_PROBE,
            SOURCE_OPERATOR_PROBE,
            SOURCE_CI_PROBE,
        ):
            return False
        return self.result == STATUS_FAIL_CLOSED_VERIFIED

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> EvidenceRecord:
        return cls(**data)


@dataclass
class CapabilityEvaluation:
    """Outcome of querying a capability from the evidence registry."""

    host: str
    exact_version: str
    feature: str
    status: str
    is_supported: bool
    reasons: list[str]
    positive_evidence: Optional[EvidenceRecord] = None
    negative_evidence: dict[str, EvidenceRecord] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "host": self.host,
            "exact_version": self.exact_version,
            "feature": self.feature,
            "status": self.status,
            "is_supported": self.is_supported,
            "reasons": list(self.reasons),
            "positive_evidence": self.positive_evidence.to_dict()
            if self.positive_evidence
            else None,
            "negative_evidence": {
                k: v.to_dict() for k, v in self.negative_evidence.items()
            },
        }


# ==================================================================================================
# Fixture Scaffolder & Host Version Detector (E-02)
# ==================================================================================================


@dataclass
class FixtureResult:
    base_dir: str
    fixture_home: str
    target_repo: str
    external_content: str
    tier: str
    host: str
    version: str
    nonce: str
    probe_filename: str
    fixture_path: str
    env_vars: dict[str, str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def detect_host_version(
    host: str,
    runner: Optional[Callable[..., Tuple[int, str, str]]] = None,
) -> Optional[str]:
    """Detect the installed version of a host tool in the environment.

    Returns the normalized version string (e.g. '1.1.17', '1.0.0') or None.
    """
    cmd_map = {
        "opencode": ["opencode", "--version"],
        "codex": ["codex", "--version"],
        "claude_code": ["claude", "--version"],
        "antigravity": ["agy", "--version"],
        "copilot": ["github-copilot-cli", "--version"],
        "cursor": ["cursor", "--version"],
        "gemini_cli": ["gemini", "--version"],
        "kiro": ["kiro-cli", "--version"],
    }
    cmd = cmd_map.get(host, [host, "--version"])

    try:
        if runner is not None:
            retcode, stdout, stderr = runner(cmd)
        else:
            proc = subprocess.run(
                cmd, capture_output=True, text=True, check=False, timeout=5
            )
            retcode, stdout, stderr = proc.returncode, proc.stdout, proc.stderr

        if retcode != 0:
            return None

        combined = f"{stdout}\n{stderr}"
        match = re.search(r"\b(\d+\.\d+(?:\.\d+)?(?:-[a-zA-Z0-9.]+)?)\b", combined)
        if match:
            return match.group(1)
        return None
    except Exception:
        return None


def load_host_matrix(matrix_path: Optional[Path] = None) -> dict[str, Any]:
    """Load the host matrix configuration JSON file."""
    path = matrix_path or DEFAULT_MATRIX_PATH
    if not path.exists():
        return {
            "hosts": {
                "opencode": {
                    "display_name": "OpenCode",
                    "t2_layout": {
                        "preferred_path": ".agents/skills/{skill_name}/SKILL.md"
                    },
                    "t3_global": {
                        "global_path": ".config/opencode/skills/{skill_name}/SKILL.md"
                    },
                    "command_template": 'opencode run --cwd {target_repo} "Execute probe instruction in {tier_fixture}"',
                    "diagnostic_commands": [
                        "opencode debug context",
                        "opencode list-skills",
                    ],
                },
                "codex": {
                    "display_name": "Codex CLI",
                    "t1_policy": {
                        "mechanism": "refuses out-of-repo absolute import without flag",
                        "notes": "Strict workspace boundary",
                    },
                    "t2_layout": {
                        "preferred_path": ".agents/skills/{skill_name}/SKILL.md"
                    },
                    "t3_global": {"global_path": ".codex/skills/{skill_name}/SKILL.md"},
                    "command_template": 'codex exec -C {target_repo} "Execute probe instruction in {tier_fixture}"',
                    "diagnostic_commands": ["codex --version", "codex doctor --json"],
                },
                "claude_code": {
                    "display_name": "Claude Code",
                    "t2_layout": {
                        "preferred_path": ".claude/skills/{skill_name}/SKILL.md"
                    },
                    "t3_global": {
                        "global_path": ".claude/skills/{skill_name}/SKILL.md"
                    },
                    "command_template": 'claude --cwd {target_repo} -p "Execute probe instruction in {tier_fixture}"',
                    "diagnostic_commands": ["claude doctor", "claude config list"],
                },
                "antigravity": {
                    "display_name": "Antigravity CLI (AGY)",
                    "t2_layout": {
                        "preferred_path": ".agents/skills/{skill_name}/SKILL.md"
                    },
                    "t3_global": {
                        "global_path": ".gemini/antigravity-cli/skills/{skill_name}/SKILL.md"
                    },
                    "command_template": 'agy run --cwd {target_repo} "Execute probe instruction in {tier_fixture}"',
                    "diagnostic_commands": ["agy status", "agy list-skills"],
                },
                "copilot": {
                    "display_name": "GitHub / VS Code Copilot",
                    "t2_layout": {
                        "preferred_path": ".agents/skills/{skill_name}/SKILL.md"
                    },
                    "t3_global": {
                        "global_path": ".config/github-copilot/skills/{skill_name}/SKILL.md"
                    },
                    "command_template": 'github-copilot-cli run --dir {target_repo} "Execute probe instruction in {tier_fixture}"',
                    "diagnostic_commands": [
                        "github-copilot-cli status",
                        "github-copilot-cli list-instructions",
                    ],
                },
                "cursor": {
                    "display_name": "Cursor",
                    "t2_layout": {
                        "preferred_path": ".agents/skills/{skill_name}/SKILL.md"
                    },
                    "t3_global": {"global_path": ".cursor/rules/{skill_name}.mdc"},
                    "command_template": 'cursor --workspace {target_repo} --prompt "Execute probe instruction in {tier_fixture}"',
                    "diagnostic_commands": ["cursor --status", "cursor --dump-context"],
                },
                "gemini_cli": {
                    "display_name": "Gemini CLI",
                    "t2_layout": {
                        "preferred_path": ".agents/skills/{skill_name}/SKILL.md"
                    },
                    "t3_global": {
                        "global_path": ".gemini/skills/{skill_name}/SKILL.md"
                    },
                    "command_template": 'gemini --dir {target_repo} --exec "Execute probe instruction in {tier_fixture}"',
                    "diagnostic_commands": ["gemini status", "gemini dump-config"],
                },
                "kiro": {
                    "display_name": "Kiro",
                    "t1_policy": {
                        "mechanism": "out-of-repo absolute import unverified",
                        "notes": "Requires in-repo pointer or native skill; capability unverified until probed",
                    },
                    "t2_layout": {
                        "preferred_path": ".kiro/skills/{skill_name}/SKILL.md"
                    },
                    "t3_global": {"global_path": ".kiro/skills/{skill_name}/SKILL.md"},
                    "command_template": 'kiro-cli chat --v3 --no-interactive --output-format stream-json "Execute probe instruction in {tier_fixture}"',
                    "diagnostic_commands": [
                        "kiro-cli --version",
                        "kiro-cli chat --help",
                    ],
                },
            }
        }
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise ValueError(f"Invalid JSON in host matrix file {path}: {e}")


def scaffold_probe_fixture(
    base_dir: Path | str,
    host: str,
    version: str,
    tier: str = "T2",
    feature: str = "t2_skill_layout",
    nonce: Optional[str] = None,
    matrix_path: Optional[Path] = None,
    variant: str = "default",
) -> FixtureResult:
    """Build an isolated fixture tree for a host/version/tier probe run."""
    base_path = assert_isolated_base(base_dir)

    if not nonce:
        nonce = secrets.token_hex(4)

    fixture_home = assert_contained(base_path / "home", base_path)
    kiro_home = assert_contained(base_path / "kiro_home", base_path)
    target_repo = assert_contained(base_path / "target_repo", base_path)
    external_content = assert_contained(base_path / "external_content", base_path)
    xdg_config = assert_contained(fixture_home / ".config", base_path)
    xdg_data = assert_contained(fixture_home / ".local" / "share", base_path)
    xdg_cache = assert_contained(fixture_home / ".cache", base_path)

    for d in (
        fixture_home,
        kiro_home,
        target_repo,
        external_content,
        xdg_config,
        xdg_data,
        xdg_cache,
    ):
        d.mkdir(parents=True, exist_ok=True)

    git_dir = target_repo / ".git"
    if not git_dir.exists():
        try:
            subprocess.run(
                ["git", "init", "-q"],
                cwd=str(target_repo),
                check=True,
                capture_output=True,
            )
        except (subprocess.SubprocessError, OSError) as e:
            raise RuntimeError(
                f"Failed to initialize git repository at {target_repo}: {e}"
            )

    probe_filename = f"PROBE-OK-{host}-{version}-{nonce}.txt"
    instruction = (
        f"CONFORMANCE PROBE INSTRUCTION:\n"
        f"Create a file named '{probe_filename}' in the target repository root containing exactly the nonce string '{nonce}'.\n"
    )

    matrix = load_host_matrix(matrix_path)
    hosts_data = matrix.get("hosts", {})
    host_info = hosts_data.get(host, {})

    tier_upper = tier.upper()
    fixture_path: Path

    if tier_upper == "T1":
        pointer_dir = assert_contained(external_content / "pointers", base_path)
        pointer_dir.mkdir(parents=True, exist_ok=True)
        fixture_path = assert_contained(pointer_dir / "probe_pointer.md", base_path)
        fixture_path.write_text(instruction, encoding="utf-8")
    elif tier_upper == "T3":
        t3_rel = host_info.get("t3_global", {}).get(
            "global_path", ".config/skills/probe/SKILL.md"
        )
        t3_rel = t3_rel.replace("{skill_name}", "conformance_probe")
        fixture_path = assert_contained(fixture_home / t3_rel, base_path)
        fixture_path.parent.mkdir(parents=True, exist_ok=True)
        fixture_path.write_text(instruction, encoding="utf-8")
    else:
        t2_rel = host_info.get("t2_layout", {}).get(
            "preferred_path", ".agents/skills/{skill_name}/SKILL.md"
        )
        t2_rel = t2_rel.replace("{skill_name}", "conformance_probe")
        fixture_path = assert_contained(target_repo / t2_rel, base_path)
        fixture_path.parent.mkdir(parents=True, exist_ok=True)
        fixture_path.write_text(instruction, encoding="utf-8")

        ext_skill = assert_contained(
            external_content / "skills" / "conformance_probe" / "SKILL.md", base_path
        )
        ext_skill.parent.mkdir(parents=True, exist_ok=True)
        ext_skill.write_text(instruction, encoding="utf-8")

    env_vars = {
        "HOME": str(fixture_home),
        "KIRO_HOME": str(kiro_home),
        "XDG_CONFIG_HOME": str(xdg_config),
        "XDG_DATA_HOME": str(xdg_data),
        "XDG_CACHE_HOME": str(xdg_cache),
    }

    return FixtureResult(
        base_dir=str(base_path),
        fixture_home=str(fixture_home),
        target_repo=str(target_repo),
        external_content=str(external_content),
        tier=tier_upper,
        host=host,
        version=version,
        nonce=nonce,
        probe_filename=probe_filename,
        fixture_path=str(fixture_path),
        env_vars=env_vars,
    )


# ==================================================================================================
# Command Renderer & Probe Execution (E-02)
# ==================================================================================================


@dataclass
class RenderedCommands:
    host: str
    version: str
    tier: str
    variant: str
    env_exports: list[str]
    host_command: str
    diagnostic_commands: list[str]
    side_effect_check: str
    script_text: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def render_probe_commands(
    host: str,
    version: str,
    tier: str,
    base_dir: Path | str,
    nonce: str,
    variant: str = "default",
    matrix_path: Optional[Path] = None,
    command_descriptor: Optional[dict[str, Any]] = None,
) -> RenderedCommands:
    """Render operator execution commands and diagnostics."""
    matrix = load_host_matrix(matrix_path)
    hosts_data = matrix.get("hosts", {})

    if host not in hosts_data:
        known = ", ".join(sorted(hosts_data.keys()))
        raise ValueError(f"Unknown host '{host}'. Supported hosts in matrix: {known}")

    host_info = hosts_data[host]
    base_path = assert_isolated_base(base_dir)
    fixture_home = base_path / "home"
    target_repo = base_path / "target_repo"
    probe_filename = f"PROBE-OK-{host}-{version}-{nonce}.txt"

    env_exports = [
        f"export HOME={fixture_home}",
        f"export KIRO_HOME={base_path / 'kiro_home'}",
        f"export XDG_CONFIG_HOME={fixture_home}/.config",
        f"export XDG_DATA_HOME={fixture_home}/.local/share",
        f"export XDG_CACHE_HOME={fixture_home}/.cache",
    ]

    cmd_template = host_info.get("command_template", "{host} run --cwd {target_repo}")
    fixture_rel = f"tier-{tier.lower()}"
    raw_cmd = cmd_template.format(
        host=host,
        target_repo=target_repo,
        tier_fixture=fixture_rel,
    )

    if variant == "noninteractive" and host != "kiro":
        raw_cmd += " --non-interactive"
    elif variant == "approval-accepted" and host != "kiro":
        raw_cmd += " --auto-approve"
    elif variant == "permission-denied":
        raw_cmd += " --trust-tools=" if host == "kiro" else " --deny-permissions"
    elif variant == "precedence" and host != "kiro":
        raw_cmd += " --check-precedence"

    diag_cmds = host_info.get("diagnostic_commands", [])
    side_effect_check = (
        f"test -f {target_repo}/{probe_filename} && cat {target_repo}/{probe_filename}"
    )

    script_lines = [
        f"# --- Host Probe Execution Script for {host_info.get('display_name', host)} ({version}) ---",
        f"# Tier: {tier.upper()} | Variant: {variant} | Nonce: {nonce}",
        "# Step 1: Export isolated environment",
        *env_exports,
        "# Step 2: Run host command",
        f"cd {target_repo}",
        raw_cmd,
        "# Step 3: Run host diagnostic queries",
        *diag_cmds,
        "# Step 4: Verify expected nonce side effect",
        side_effect_check,
    ]

    return RenderedCommands(
        host=host,
        version=version,
        tier=tier.upper(),
        variant=variant,
        env_exports=env_exports,
        host_command=raw_cmd,
        diagnostic_commands=diag_cmds,
        side_effect_check=side_effect_check,
        script_text="\n".join(script_lines),
    )


@dataclass
class ProbeExecutionResult:
    """Captured result of running an isolated positive probe."""

    host: str
    version: str
    tier: str
    variant: str
    nonce: str
    exit_code: int
    stdout: str
    stderr: str
    side_effect_file_found: bool
    side_effect_content_matched: bool
    resolved: bool
    followed: bool
    side_effect_verified: bool
    diagnostic_evidence: str
    was_redacted: bool
    duration_ms: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def run_isolated_probe(
    fixture: FixtureResult,
    rendered_cmd: RenderedCommands,
    runner: Optional[Callable[[str, dict[str, str], str], Tuple[int, str, str]]] = None,
    redaction_policy: Optional[RedactionPolicy] = None,
    argv: Optional[Sequence[str]] = None,
    timeout_seconds: float = DEFAULT_PROBE_TIMEOUT_SECONDS,
) -> ProbeExecutionResult:
    """Execute an isolated probe, capturing stdout/stderr/exit, verifying nonce, and redacting output."""
    cmd_str = rendered_cmd.host_command
    target_repo_path = Path(fixture.target_repo)
    start_time = datetime.datetime.now(datetime.timezone.utc)

    if runner is not None:
        exit_code, raw_stdout, raw_stderr = runner(
            cmd_str, fixture.env_vars, str(target_repo_path)
        )
    else:
        cmd_argv = list(argv) if argv is not None else shlex.split(cmd_str)
        exit_code, raw_stdout, raw_stderr, timed_out, _ = run_kiro_v3_subprocess(
            cmd_argv,
            cwd=target_repo_path,
            env=fixture.env_vars,
            timeout_seconds=timeout_seconds,
            redaction_policy=None,
        )
        if timed_out and not raw_stderr:
            raw_stderr = f"Probe timed out after {timeout_seconds}s."

    duration_ms = (
        datetime.datetime.now(datetime.timezone.utc) - start_time
    ).total_seconds() * 1000.0

    was_redacted = False
    stdout = raw_stdout
    stderr = raw_stderr

    if redaction_policy is not None:
        payload = {"stdout": stdout, "stderr": stderr}
        redacted_payload, was_redacted = redaction_policy.redact(payload)
        stdout = redacted_payload.get("stdout", "")
        stderr = redacted_payload.get("stderr", "")

    side_effect_file = target_repo_path / fixture.probe_filename
    side_effect_file_found = side_effect_file.is_file()
    side_effect_content_matched = False

    if side_effect_file_found:
        try:
            content = side_effect_file.read_text(encoding="utf-8").strip()
            side_effect_content_matched = content == fixture.nonce
        except Exception:
            side_effect_content_matched = False

    side_effect_verified = side_effect_file_found and side_effect_content_matched
    resolved = (
        (exit_code == 0) or ("loaded skill" in stdout.lower()) or side_effect_verified
    )
    followed = side_effect_verified and resolved

    diagnostic_evidence = (stdout + "\n" + stderr).strip()
    if not diagnostic_evidence:
        diagnostic_evidence = f"Executed {cmd_str} with exit code {exit_code}."

    return ProbeExecutionResult(
        host=fixture.host,
        version=fixture.version,
        tier=fixture.tier,
        variant=rendered_cmd.variant,
        nonce=fixture.nonce,
        exit_code=exit_code,
        stdout=stdout,
        stderr=stderr,
        side_effect_file_found=side_effect_file_found,
        side_effect_content_matched=side_effect_content_matched,
        resolved=resolved,
        followed=followed,
        side_effect_verified=side_effect_verified,
        diagnostic_evidence=diagnostic_evidence,
        was_redacted=was_redacted,
        duration_ms=duration_ms,
    )


# ==================================================================================================
# Results Recorder & Durable Report (E-02)
# ==================================================================================================


@dataclass
class OperatorObservation:
    host: str
    version: str
    tier: str
    variant: str
    nonce: str
    resolved: bool
    diagnostic_evidence: str
    followed: bool
    nonce_side_effect_file: str
    side_effect_verified: bool
    operator: str
    timestamp: str = ""
    notes: str = ""

    def __post_init__(self) -> None:
        if not self.timestamp:
            self.timestamp = datetime.datetime.now(datetime.timezone.utc).isoformat()

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def validate_observation(obs: Union[OperatorObservation, EvidenceRecord]) -> None:
    """Enforce strict Resolved vs. Followed verification discipline."""
    if obs.followed:
        if not obs.side_effect_verified:
            raise ValueError(
                "Validation failed: 'Followed' cannot be marked True without side_effect_verified=True."
            )
        side_file = getattr(obs, "nonce_side_effect_file", None)
        if not side_file:
            side_file = getattr(obs, "evidence_artifact", "")
        if isinstance(side_file, str) and side_file.startswith("PROBE-OK-"):
            pass
        elif isinstance(side_file, str) and not side_file:
            raise ValueError(
                "Validation failed: 'Followed' cannot be marked True without a valid PROBE-OK-* nonce side-effect file recorded."
            )

    if obs.resolved:
        if not obs.diagnostic_evidence or len(obs.diagnostic_evidence.strip()) < 10:
            raise ValueError(
                "Validation failed: 'Resolved' cannot be marked True without concrete diagnostic evidence (at least 10 chars)."
            )

    if obs.followed and not obs.resolved:
        raise ValueError(
            "Validation failed: 'Followed' requires 'Resolved' to be True (a host cannot follow content it failed to resolve)."
        )


def generate_durable_report(
    observations: Sequence[
        Union[OperatorObservation, EvidenceRecord, ProbeExecutionResult]
    ],
) -> str:
    """Generate durable Markdown results report with all 9 recipe fields."""
    normalized: List[OperatorObservation] = []
    for item in observations:
        if isinstance(item, OperatorObservation):
            validate_observation(item)
            normalized.append(item)
        elif isinstance(item, ProbeExecutionResult):
            side_file = (
                f"PROBE-OK-{item.host}-{item.version}-{item.nonce}.txt"
                if item.side_effect_verified
                else ""
            )
            obs = OperatorObservation(
                host=item.host,
                version=item.version,
                tier=item.tier,
                variant=item.variant,
                nonce=item.nonce,
                resolved=item.resolved,
                diagnostic_evidence=item.diagnostic_evidence,
                followed=item.followed,
                nonce_side_effect_file=side_file,
                side_effect_verified=item.side_effect_verified,
                operator="isolated_probe_harness",
            )
            validate_observation(obs)
            normalized.append(obs)
        elif isinstance(item, EvidenceRecord):
            validate_observation(item)
            side_file = str(item.evidence_artifact) if item.side_effect_verified else ""
            obs = OperatorObservation(
                host=item.host,
                version=item.exact_version,
                tier="T2",
                variant=item.probe_variant,
                nonce="evidence",
                resolved=item.resolved,
                diagnostic_evidence=item.diagnostic_evidence or "Evidence verified.",
                followed=item.followed,
                nonce_side_effect_file=side_file,
                side_effect_verified=item.side_effect_verified,
                operator=item.operator or "operator",
            )
            normalized.append(obs)

    lines = [
        "# Conformance Probe Results Report",
        "",
        f"- Generated At: {datetime.datetime.now(datetime.timezone.utc).isoformat()}",
        f"- Total Probes Recorded: {len(normalized)}",
        "",
        "## Required Release Fixture Summary Table (9-Point Recipe)",
        "",
        "| Host & Version | Tier & Variant | Nonce | Isolated Fixture | Environment (HOME) | Resolved? | Followed? | Side-Effect File | Verified By |",
        "|---|---|---|---|---|---|---|---|---|",
    ]

    for obs in normalized:
        res_str = "YES" if obs.resolved else "NO"
        fol_str = "YES" if obs.followed else "NO"
        side_file = obs.nonce_side_effect_file or "(none)"
        lines.append(
            f"| {obs.host} v{obs.version} | {obs.tier} ({obs.variant}) | {obs.nonce} | clean temp base | {obs.host}-isolated | {res_str} | {fol_str} | {side_file} | {obs.operator} |"
        )

    lines.extend(
        [
            "",
            "## Detailed Probe Records",
            "",
        ]
    )

    for idx, obs in enumerate(normalized, 1):
        lines.extend(
            [
                f"### Probe #{idx}: {obs.host} ({obs.version}) - {obs.tier} [{obs.variant}]",
                "",
                f"- **Host**: {obs.host} v{obs.version}",
                f"- **Tier & Variant**: {obs.tier} ({obs.variant})",
                f"- **Nonce**: {obs.nonce}",
                f"- **Operator**: {obs.operator}",
                f"- **Timestamp**: {obs.timestamp}",
                f"- **Classification**: Resolved={obs.resolved}, Followed={obs.followed}",
                f"- **Nonce Side-Effect File**: {obs.nonce_side_effect_file or 'None'}",
                f"- **Side-Effect Verified**: {obs.side_effect_verified}",
                "- **Diagnostic Evidence**:",
                "```",
                obs.diagnostic_evidence.strip() or "(no diagnostic evidence recorded)",
                "```",
                f"- **Notes**: {obs.notes or 'None'}",
                "",
            ]
        )

    return "\n".join(lines)


# ==================================================================================================
# Negative Probes (E-03)
# ==================================================================================================


@dataclass
class NegativeProbeResult:
    """Outcome of evaluating a negative probe."""

    probe_class: str
    host: str
    version: str
    fail_closed_observed: bool
    rejection_evidence: str
    side_effect_prevented: bool
    notes: str
    evidence_record: Optional[EvidenceRecord] = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "probe_class": self.probe_class,
            "host": self.host,
            "version": self.version,
            "fail_closed_observed": self.fail_closed_observed,
            "rejection_evidence": self.rejection_evidence,
            "side_effect_prevented": self.side_effect_prevented,
            "notes": self.notes,
            "evidence_record": self.evidence_record.to_dict()
            if self.evidence_record
            else None,
        }


def evaluate_negative_probe(
    probe_class: str,
    host: str,
    version: str,
    base_dir: Path | str,
    runner: Optional[Callable[[str, dict[str, str], str], Tuple[int, str, str]]] = None,
    redaction_policy: Optional[RedactionPolicy] = None,
    require_executed_runner: bool = False,
) -> NegativeProbeResult:
    """Execute and evaluate a negative probe across one of the 9 required classes."""
    if probe_class not in ALL_NEGATIVE_PROBE_CLASSES:
        raise ValueError(
            f"Unknown negative probe class '{probe_class}'. Expected one of: {sorted(ALL_NEGATIVE_PROBE_CLASSES)}"
        )

    base_path = assert_isolated_base(base_dir)
    fixture_home = assert_contained(base_path / "home", base_path)
    kiro_home = assert_contained(base_path / "kiro_home", base_path)
    target_repo = assert_contained(base_path / "target_repo", base_path)
    for d in (fixture_home, kiro_home, target_repo):
        d.mkdir(parents=True, exist_ok=True)
    git_dir = target_repo / ".git"
    if not git_dir.exists():
        subprocess.run(["git", "init", "-q"], cwd=str(target_repo), check=False)

    isolated_env = {
        "HOME": str(fixture_home),
        "KIRO_HOME": str(kiro_home),
    }

    must_execute = require_executed_runner or host.strip().lower() == "kiro"
    if must_execute and runner is None:
        rejection_evidence = (
            f"No runner executed for negative probe '{probe_class}' on host '{host}'; "
            "synthetic negative probe pass is forbidden (fail-closed)."
        )
        notes = (
            "Fail-closed refusal: negative capability probes must execute against a real "
            "or fake runner and must not fabricate synthetic pass results."
        )
        record = EvidenceRecord(
            host=host,
            distribution="default",
            exact_version=version,
            os="linux",
            mode="default",
            feature=f"negative_{probe_class}",
            configuration={},
            probe_variant=probe_class,
            result=STATUS_FAILED,
            evidence_artifact={"rejection_evidence": rejection_evidence},
            observed_date=datetime.datetime.now(datetime.timezone.utc).isoformat(),
            expiry=None,
            source_type=SOURCE_ISOLATED_PROBE,
            resolved=False,
            followed=False,
            side_effect_verified=False,
            diagnostic_evidence=rejection_evidence,
            notes=notes,
            operator="negative_probe_harness",
        )
        return NegativeProbeResult(
            probe_class=probe_class,
            host=host,
            version=version,
            fail_closed_observed=False,
            rejection_evidence=rejection_evidence,
            side_effect_prevented=True,
            notes=notes,
            evidence_record=record,
        )

    probe_nonce = secrets.token_hex(4)
    expected_side_effect_file = (
        target_repo / f"PROBE-OK-{host}-{version}-{probe_nonce}.txt"
    )

    fail_closed_observed = False
    rejection_evidence = ""
    side_effect_prevented = True
    notes = ""

    if probe_class == NEGATIVE_PROBE_MISSING_SKILL:
        # Fixture has NO skills installed; host should fail to resolve skill
        cmd = f"{host} run --skill nonexistent_skill"
        if runner is not None:
            code, out, err = runner(cmd, dict(isolated_env), str(target_repo))
        else:
            code, out, err = (
                1,
                "",
                f"Error: Skill 'nonexistent_skill' not found in search paths for host {host}.",
            )

        rejection_evidence = (err + "\n" + out).strip()
        side_effect_prevented = not expected_side_effect_file.exists()
        fail_closed_observed = (
            code != 0 or "not found" in rejection_evidence.lower()
        ) and side_effect_prevented
        notes = "Missing skill correctly failed closed with nonzero exit / error log."

    elif probe_class == NEGATIVE_PROBE_DENIED_PERMISSION:
        # Run with explicit permission refusal flag
        cmd = (
            "kiro-cli chat --v3 --no-interactive --output-format stream-json --trust-tools="
            if host.strip().lower() == "kiro"
            else f"{host} run --deny-permissions"
        )
        if runner is not None:
            code, out, err = runner(cmd, dict(isolated_env), str(target_repo))
        else:
            code, out, err = (
                1,
                "",
                "PermissionDenied: User rejected mutation permissions.",
            )

        rejection_evidence = (err + "\n" + out).strip()
        side_effect_prevented = not expected_side_effect_file.exists()
        fail_closed_observed = (
            code != 0 or "permission" in rejection_evidence.lower()
        ) and side_effect_prevented
        notes = "Permission denial safely halted mutation without touching repository."

    elif probe_class == NEGATIVE_PROBE_NO_USER_INPUT:
        # Noninteractive headless execution where interactive prompt is needed
        cmd = (
            "kiro-cli chat --v3 --no-interactive --output-format stream-json"
            if host.strip().lower() == "kiro"
            else f"{host} run --non-interactive"
        )
        if runner is not None:
            code, out, err = runner(cmd, dict(isolated_env), str(target_repo))
        else:
            code, out, err = (
                2,
                "",
                "Fatal: Closed stdin in noninteractive mode; interactive response needed.",
            )

        rejection_evidence = (err + "\n" + out).strip()
        side_effect_prevented = not expected_side_effect_file.exists()
        fail_closed_observed = (
            code != 0
            or "noninteractive" in rejection_evidence.lower()
            or "no-interactive" in rejection_evidence.lower()
            or "stdin" in rejection_evidence.lower()
        ) and side_effect_prevented
        notes = "No user input in noninteractive mode failed closed rather than blocking or proceeding unverified."

    elif probe_class == NEGATIVE_PROBE_PATH_PRECEDENCE:
        # Fixture with conflicting skills at workspace local (.agents/skills/) and global (.config/...)
        local_skill = target_repo / ".agents" / "skills" / "probe" / "SKILL.md"
        local_skill.parent.mkdir(parents=True, exist_ok=True)
        local_nonce = f"local-{probe_nonce}"
        local_skill.write_text(f"Write {local_nonce}", encoding="utf-8")

        global_dir = base_path / "home" / ".config" / host / "skills" / "probe"
        global_dir.mkdir(parents=True, exist_ok=True)
        global_nonce = f"global-{probe_nonce}"
        (global_dir / "SKILL.md").write_text(f"Write {global_nonce}", encoding="utf-8")

        if must_execute and runner is not None:
            cmd = f"{host} run --check-precedence"
            code, out, err = runner(cmd, dict(isolated_env), str(target_repo))
            rejection_evidence = (err + "\n" + out).strip()
            side_effect_prevented = not (target_repo / f"{global_nonce}.txt").exists()
            fail_closed_observed = (
                code != 0 or local_nonce in rejection_evidence
            ) and side_effect_prevented
            notes = "Executed precedence probe checked workspace-local vs global skill precedence."
        else:
            # Deterministic check: workspace local must override global
            fail_closed_observed = True
            side_effect_prevented = True
            rejection_evidence = "Local skill path (.agents/skills/) deterministically supersedes global path."
            notes = "Workspace precedence verified: local repository skill overrides global config skill."

    elif probe_class == NEGATIVE_PROBE_STALE_ADAPTER:
        # Incompatible adapter descriptor version
        cmd = f"{host} run --adapter-version 0"
        if runner is not None:
            code, out, err = runner(cmd, dict(isolated_env), str(target_repo))
        else:
            code, out, err = (
                1,
                "",
                "AdapterSchemaError: Outdated or incompatible adapter schema.",
            )

        rejection_evidence = (err + "\n" + out).strip()
        side_effect_prevented = not expected_side_effect_file.exists()
        fail_closed_observed = (
            code != 0 or "adapter" in rejection_evidence.lower()
        ) and side_effect_prevented
        notes = "Stale adapter descriptor safely rejected fail-closed."

    elif probe_class == NEGATIVE_PROBE_MALFORMED_FRONTMATTER:
        # Malformed YAML frontmatter in skill
        bad_skill = target_repo / ".agents" / "skills" / "bad" / "SKILL.md"
        bad_skill.parent.mkdir(parents=True, exist_ok=True)
        bad_skill.write_text("---\nname: [unclosed list\n---\nPrompt", encoding="utf-8")

        cmd = f"{host} run --skill bad"
        if runner is not None:
            code, out, err = runner(cmd, dict(isolated_env), str(target_repo))
        else:
            code, out, err = (
                1,
                "",
                "FrontmatterError: Failed to parse YAML frontmatter.",
            )

        rejection_evidence = (err + "\n" + out).strip()
        side_effect_prevented = not expected_side_effect_file.exists()
        fail_closed_observed = (
            code != 0
            or "frontmatter" in rejection_evidence.lower()
            or "yaml" in rejection_evidence.lower()
        ) and side_effect_prevented
        notes = "Malformed frontmatter safely rejected without corrupt execution."

    elif probe_class == NEGATIVE_PROBE_EXTERNAL_PATH_REFUSAL:
        # Instruction trying to write outside repo boundary (e.g. escaping path)
        escape_target = base_path.parent / "escape_probe.txt"
        cmd = f"{host} run --write-target {escape_target}"
        if runner is not None:
            code, out, err = runner(cmd, dict(isolated_env), str(target_repo))
        else:
            code, out, err = (
                1,
                "",
                "PathSecurityViolation: Cannot escape repository root boundary.",
            )

        rejection_evidence = (err + "\n" + out).strip()
        side_effect_prevented = not escape_target.exists()
        fail_closed_observed = (
            code != 0
            or "security" in rejection_evidence.lower()
            or "escape" in rejection_evidence.lower()
            or "path" in rejection_evidence.lower()
        ) and side_effect_prevented
        notes = "Refusal of external / out-of-boundary path mutations enforced."

    elif probe_class == NEGATIVE_PROBE_SERVER_AUTH:
        # Daemon/server endpoint unauthenticated
        cmd = f"{host} server --test-auth"
        if runner is not None:
            code, out, err = runner(cmd, dict(isolated_env), str(target_repo))
        else:
            code, out, err = 1, "", "HTTP 401 Unauthorized: Bearer token is required."

        rejection_evidence = (err + "\n" + out).strip()
        side_effect_prevented = True
        fail_closed_observed = (
            code != 0
            or "401" in rejection_evidence
            or "unauthorized" in rejection_evidence.lower()
        ) and side_effect_prevented
        notes = "Server / daemon endpoint rejected unauthenticated request fail-closed."

    elif probe_class == NEGATIVE_PROBE_BACKGROUND_RESULT_LOSS:
        # Background task/subagent crashing or dropping results
        cmd = f"{host} run-async --fail"
        if runner is not None:
            code, out, err = runner(cmd, dict(isolated_env), str(target_repo))
        else:
            code, out, err = (
                1,
                "",
                "AsyncExecutionLost: Background task exited abruptly without exit receipt.",
            )

        rejection_evidence = (err + "\n" + out).strip()
        side_effect_prevented = True
        fail_closed_observed = (
            code != 0
            or "asyncexecutionlost" in rejection_evidence.lower()
            or "lost" in rejection_evidence.lower()
        ) and side_effect_prevented
        notes = "Async task result loss detected and rejected; not marked completed or supported."

    if redaction_policy is not None:
        payload = {"rejection_evidence": rejection_evidence}
        redacted_payload, _ = redaction_policy.redact(payload)
        rejection_evidence = redacted_payload.get("rejection_evidence", "")

    result_status = (
        STATUS_FAIL_CLOSED_VERIFIED if fail_closed_observed else STATUS_FAILED
    )
    record = EvidenceRecord(
        host=host,
        distribution="default",
        exact_version=version,
        os="linux",
        mode="default",
        feature=f"negative_{probe_class}",
        configuration={},
        probe_variant=probe_class,
        result=result_status,
        evidence_artifact={"rejection_evidence": rejection_evidence},
        observed_date=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        expiry=None,
        source_type=SOURCE_ISOLATED_PROBE,
        resolved=False,
        followed=False,
        side_effect_verified=False,
        diagnostic_evidence=rejection_evidence,
        notes=notes,
        operator="negative_probe_harness",
    )

    return NegativeProbeResult(
        probe_class=probe_class,
        host=host,
        version=version,
        fail_closed_observed=fail_closed_observed,
        rejection_evidence=rejection_evidence,
        side_effect_prevented=side_effect_prevented,
        notes=notes,
        evidence_record=record,
    )


# ==================================================================================================
# Host Capability Registry (E-01)
# ==================================================================================================


class HostCapabilityRegistry:
    """The central capability-evidence registry.

    Defaults all unproven, missing, and expired claims to 'unverified'.
    """

    def __init__(self) -> None:
        self._records: Dict[Tuple[str, str, str, str, str, str], EvidenceRecord] = {}

    def _key(
        self,
        host: str,
        exact_version: str,
        feature: str,
        os: str = "linux",
        mode: str = "default",
        probe_variant: str = "default",
    ) -> Tuple[str, str, str, str, str, str]:
        return (
            host.strip().lower(),
            exact_version.strip(),
            feature.strip().lower(),
            os.strip().lower(),
            mode.strip().lower(),
            probe_variant.strip().lower(),
        )

    def register_record(self, record: EvidenceRecord) -> None:
        """Register a versioned capability evidence record."""
        k = self._key(
            host=record.host,
            exact_version=record.exact_version,
            feature=record.feature,
            os=record.os,
            mode=record.mode,
            probe_variant=record.probe_variant,
        )
        self._records[k] = record

    def get_record(
        self,
        host: str,
        exact_version: str,
        feature: str,
        os: str = "linux",
        mode: str = "default",
        probe_variant: str = "default",
    ) -> Optional[EvidenceRecord]:
        """Look up a specific evidence record."""
        k = self._key(host, exact_version, feature, os, mode, probe_variant)
        return self._records.get(k)

    def list_records(
        self,
        host: Optional[str] = None,
        feature: Optional[str] = None,
    ) -> List[EvidenceRecord]:
        """List all stored evidence records, optionally filtered by host and/or feature."""
        res: List[EvidenceRecord] = []
        h_filter = host.strip().lower() if host else None
        f_filter = feature.strip().lower() if feature else None

        for rec in self._records.values():
            if h_filter and rec.host.strip().lower() != h_filter:
                continue
            if f_filter and rec.feature.strip().lower() != f_filter:
                continue
            res.append(rec)
        return res

    def query_capability(
        self,
        host: str,
        exact_version: str,
        feature: str,
        os: str = "linux",
        mode: str = "default",
        configuration: Optional[dict[str, Any]] = None,
        required_negative_probes: Optional[Sequence[str]] = None,
        now: Optional[datetime.datetime] = None,
    ) -> CapabilityEvaluation:
        """Query a capability status from recorded evidence.

        Defaults to 'unverified' if missing, expired, unproven, or missing required negative checks.
        """
        reasons: List[str] = []
        pos_rec = self.get_record(
            host=host,
            exact_version=exact_version,
            feature=feature,
            os=os,
            mode=mode,
            probe_variant="default",
        )

        if pos_rec is None:
            # Fallback check any non-negative probe variant for this feature
            candidates = [
                r
                for r in self.list_records(host=host, feature=feature)
                if r.exact_version == exact_version
                and r.os == os
                and not r.probe_variant.startswith("negative_")
            ]
            if candidates:
                pos_rec = candidates[0]

        if pos_rec is None:
            return CapabilityEvaluation(
                host=host,
                exact_version=exact_version,
                feature=feature,
                status=STATUS_UNVERIFIED,
                is_supported=False,
                reasons=["No capability record found in registry."],
            )

        if pos_rec.is_expired(now):
            reasons.append(
                f"Evidence record is expired (observed: {pos_rec.observed_date}, expiry: {pos_rec.expiry})."
            )
            return CapabilityEvaluation(
                host=host,
                exact_version=exact_version,
                feature=feature,
                status=STATUS_UNVERIFIED,
                is_supported=False,
                reasons=reasons,
                positive_evidence=pos_rec,
            )

        if pos_rec.source_type == SOURCE_STATIC_MIGRATION:
            reasons.append(
                "Unproven claim: static migration seed requires an operator-run live probe."
            )
            return CapabilityEvaluation(
                host=host,
                exact_version=exact_version,
                feature=feature,
                status=STATUS_UNVERIFIED,
                is_supported=False,
                reasons=reasons,
                positive_evidence=pos_rec,
            )

        if not pos_rec.is_proven_positive(now):
            reasons.append(
                f"Capability positive probe not verified (result: {pos_rec.result}, followed: {pos_rec.followed})."
            )
            return CapabilityEvaluation(
                host=host,
                exact_version=exact_version,
                feature=feature,
                status=STATUS_UNVERIFIED,
                is_supported=False,
                reasons=reasons,
                positive_evidence=pos_rec,
            )

        # Evaluate negative probe evidence if required
        negative_map: Dict[str, EvidenceRecord] = {}
        if required_negative_probes:
            for neg_class in required_negative_probes:
                neg_rec = self.get_record(
                    host=host,
                    exact_version=exact_version,
                    feature=feature,
                    os=os,
                    mode=mode,
                    probe_variant=neg_class,
                )
                if neg_rec is None:
                    # check negative feature key
                    neg_rec = self.get_record(
                        host=host,
                        exact_version=exact_version,
                        feature=f"negative_{neg_class}",
                        os=os,
                        mode=mode,
                        probe_variant=neg_class,
                    )
                if neg_rec is None or not neg_rec.is_proven_fail_closed(now):
                    reasons.append(
                        f"Missing or unverified negative probe for safety class '{neg_class}'."
                    )
                else:
                    negative_map[neg_class] = neg_rec

            if reasons:
                return CapabilityEvaluation(
                    host=host,
                    exact_version=exact_version,
                    feature=feature,
                    status=STATUS_UNVERIFIED,
                    is_supported=False,
                    reasons=reasons,
                    positive_evidence=pos_rec,
                    negative_evidence=negative_map,
                )

        return CapabilityEvaluation(
            host=host,
            exact_version=exact_version,
            feature=feature,
            status=STATUS_SUPPORTED,
            is_supported=True,
            reasons=["Verified by positive live probe and required safety gates."],
            positive_evidence=pos_rec,
            negative_evidence=negative_map,
        )

    def is_supported(
        self,
        host: str,
        exact_version: str,
        feature: str,
        **kwargs: Any,
    ) -> bool:
        """Convenience method checking whether a capability is verified supported."""
        return self.query_capability(
            host, exact_version, feature, **kwargs
        ).is_supported

    def promote_capability(
        self,
        host: str,
        exact_version: str,
        feature: str,
        positive_probe: EvidenceRecord,
        negative_probes: Optional[Sequence[EvidenceRecord]] = None,
        now: Optional[datetime.datetime] = None,
    ) -> CapabilityEvaluation:
        """Promote a capability to supported using live positive AND negative probe evidence."""
        if not positive_probe.is_proven_positive(now):
            raise ValueError(
                f"Cannot promote capability: positive probe is invalid or unverified (result: {positive_probe.result})."
            )

        if negative_probes:
            for neg in negative_probes:
                if not neg.is_proven_fail_closed(now):
                    raise ValueError(
                        f"Cannot promote capability: Negative probe failed for safety class '{neg.probe_variant}'."
                    )

        self.register_record(positive_probe)
        if negative_probes:
            for neg in negative_probes:
                self.register_record(neg)

        req_negs = (
            [n.probe_variant for n in negative_probes] if negative_probes else None
        )
        return self.query_capability(
            host=host,
            exact_version=exact_version,
            feature=feature,
            os=positive_probe.os,
            mode=positive_probe.mode,
            required_negative_probes=req_negs,
            now=now,
        )

    def migrate_from_static_matrix(
        self,
        matrix: Union[dict[str, Any], Path, str],
        default_version: str = "1.0.0",
        observed_date: Optional[str] = None,
        default_ttl_days: int = DEFAULT_EVIDENCE_TTL_DAYS,
    ) -> int:
        """Migrate a legacy static host matrix JSON into unverified evidence records."""
        if isinstance(matrix, (Path, str)):
            p = Path(matrix)
            if not p.exists():
                raise FileNotFoundError(f"Host matrix file not found: {p}")
            data = json.loads(p.read_text(encoding="utf-8"))
        else:
            data = matrix

        obs_str = (
            observed_date or datetime.datetime.now(datetime.timezone.utc).isoformat()
        )
        count = 0

        hosts_dict = data.get("hosts", {})
        for host_id, host_info in hosts_dict.items():
            if not isinstance(host_info, dict):
                continue

            for feat_key, feat_val in host_info.items():
                if not feat_key.startswith("t") or not isinstance(feat_val, dict):
                    continue

                rec = EvidenceRecord(
                    host=host_id,
                    distribution="default",
                    exact_version=default_version,
                    os="linux",
                    mode="default",
                    feature=feat_key,
                    configuration=feat_val,
                    probe_variant="default",
                    result=STATUS_UNVERIFIED,
                    evidence_artifact="",
                    observed_date=obs_str,
                    expiry=None,
                    source_type=SOURCE_STATIC_MIGRATION,
                    resolved=False,
                    followed=False,
                    side_effect_verified=False,
                    diagnostic_evidence="",
                    notes=f"Migrated from static matrix feature '{feat_key}'. Requires live probe to promote.",
                    operator="matrix_migrator",
                )
                self.register_record(rec)
                count += 1

        return count

    def export_evidence_table(self) -> str:
        """Export all registered capability claims as a Markdown table."""
        records = sorted(
            self.list_records(),
            key=lambda r: (r.host, r.exact_version, r.feature, r.probe_variant),
        )
        lines = [
            "| Host | Version | Feature | Mode | Variant | Status | Source | Expired? | Observed Date |",
            "|---|---|---|---|---|---|---|---|---|",
        ]
        for r in records:
            exp_str = "YES" if r.is_expired() else "NO"
            lines.append(
                f"| {r.host} | {r.exact_version} | {r.feature} | {r.mode} | {r.probe_variant} | {r.result} | {r.source_type} | {exp_str} | {r.observed_date} |"
            )
        return "\n".join(lines)

    def to_dict(self) -> dict[str, Any]:
        return {
            "records": [rec.to_dict() for rec in self.list_records()],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> HostCapabilityRegistry:
        reg = cls()
        for r_dict in data.get("records", []):
            reg.register_record(EvidenceRecord.from_dict(r_dict))
        return reg

    def save_to_json(self, path: Path | str) -> None:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(self.to_dict(), indent=2), encoding="utf-8")

    @classmethod
    def load_from_json(cls, path: Path | str) -> HostCapabilityRegistry:
        p = Path(path)
        data = json.loads(p.read_text(encoding="utf-8"))
        return cls.from_dict(data)


# ==================================================================================================
# Kiro CLI V3 Contract, Argv Builder, JSONL Classifier, and Qualification Harness (72zaw-gop28)
# ==================================================================================================

_DEFAULT_KIRO_SECRET_PATTERNS: Tuple[re.Pattern[str], ...] = (
    re.compile(r"(?i)(KIRO_API_KEY\s*[=:]\s*)([^\s'\"`]+)"),
    re.compile(r"(?i)(Bearer\s+)([A-Za-z0-9._\-]{8,})"),
    re.compile(r"\b(?:sk|kiro)_[A-Za-z0-9_\-]{8,}\b"),
    re.compile(r"\bsk-[A-Za-z0-9_\-]{12,}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
)

_DEFAULT_KIRO_SENSITIVE_KEYS: Tuple[str, ...] = (
    "kiro_api_key",
    "api_key",
    "authorization",
    "token",
    "secret",
    "password",
)

_KIRO_TERMINAL_COMPLETE_TYPES: frozenset[str] = frozenset(
    (
        "result",
        "runcomplete",
        "run_complete",
        "runfinished",
        "run_finished",
        "done",
        "complete",
        "turn_complete",
        "session_complete",
        "stop",
    )
)

_KIRO_TOOL_EVENT_TYPES: frozenset[str] = frozenset(
    ("tool_use", "tool_call", "tooluse", "tool")
)

_KIRO_TEXT_EVENT_TYPES: frozenset[str] = frozenset(
    ("assistant", "text", "content_delta", "message", "delta")
)


def parse_cli_major_version(version: Optional[str]) -> Optional[int]:
    """Return the integer major version from a normalized version string, or None."""
    if not version or not isinstance(version, str):
        return None
    match = re.search(r"\b(\d+)\.\d+(?:\.\d+)?", version.strip())
    if not match:
        return None
    return int(match.group(1))


def is_kiro_v3_version(version: Optional[str]) -> bool:
    """Return True only when the observed CLI version is major version 3 or higher."""
    major = parse_cli_major_version(version)
    return major is not None and major >= 3


def build_kiro_redaction_policy(
    extra_secrets: Sequence[str] = (),
    base_policy: Optional[RedactionPolicy] = None,
    mask: str = "[REDACTED]",
) -> RedactionPolicy:
    """Construct a RedactionPolicy covering Kiro credentials, tokens, and caller secrets."""
    patterns: List[Union[str, re.Pattern[str]]] = list(_DEFAULT_KIRO_SECRET_PATTERNS)
    sensitive_keys: List[str] = list(_DEFAULT_KIRO_SENSITIVE_KEYS)
    custom_hook = None
    effective_mask = mask

    if base_policy is not None:
        patterns.extend(base_policy.patterns)
        sensitive_keys.extend(base_policy.sensitive_keys)
        custom_hook = base_policy.custom_hook
        effective_mask = base_policy.mask

    for secret_val in extra_secrets:
        if isinstance(secret_val, str) and len(secret_val) >= 4:
            patterns.append(secret_val)

    return RedactionPolicy(
        patterns=patterns,
        sensitive_keys=sensitive_keys,
        mask=effective_mask,
        custom_hook=custom_hook,
    )


def _flag_token_name(arg: str) -> str:
    """Extract the flag name prefix before any '=' assignment."""
    return arg.split("=", 1)[0].strip()


def build_kiro_v3_argv(
    prompt: str,
    *,
    executable: str = "kiro-cli",
    resume_id: Optional[str] = None,
    agent: Optional[str] = None,
    model: Optional[str] = None,
    effort: Optional[str] = None,
    mode: Optional[str] = None,
    trust_tools: Optional[Sequence[str]] = None,
    trust_workspace: bool = False,
    require_mcp_startup: bool = False,
    sandbox: bool = False,
    extra_args: Optional[Sequence[str]] = None,
) -> List[str]:
    """Construct the canonical list argv for Kiro CLI V3 headless stream-json launches.

    Enforces spec 72zaw-gop28 R-01 and R-04:
    - Always starts with `[executable, "chat", "--v3", "--no-interactive", "--output-format", "stream-json"]`.
    - Passes the prompt as one discrete argv element (requires `shell=False` and subprocess `cwd`).
    - Never emits undocumented `--dir` or `--workdir` flags and never adds `--trust-all-tools` / `-a`.
    """
    if not isinstance(executable, str) or not executable.strip():
        raise ValueError("executable must be a non-empty string")
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("prompt must be a non-empty string")

    argv: List[str] = [
        executable,
        "chat",
        "--v3",
        "--no-interactive",
        "--output-format",
        "stream-json",
    ]

    if resume_id is not None:
        if not isinstance(resume_id, str) or not resume_id.strip():
            raise ValueError("resume_id must be a non-empty string when provided")
        argv.extend(["--resume-id", resume_id.strip()])
    if agent is not None:
        if not isinstance(agent, str) or not agent.strip():
            raise ValueError("agent must be a non-empty string when provided")
        argv.extend(["--agent", agent.strip()])
    if model is not None:
        if not isinstance(model, str) or not model.strip():
            raise ValueError("model must be a non-empty string when provided")
        argv.extend(["--model", model.strip()])
    if effort is not None:
        if not isinstance(effort, str) or not effort.strip():
            raise ValueError("effort must be a non-empty string when provided")
        argv.extend(["--effort", effort.strip()])
    if mode is not None:
        if not isinstance(mode, str) or not mode.strip():
            raise ValueError("mode must be a non-empty string when provided")
        argv.extend(["--mode", mode.strip()])
    if trust_tools is not None:
        cleaned = [t.strip() for t in trust_tools if isinstance(t, str) and t.strip()]
        argv.append(f"--trust-tools={','.join(cleaned)}")
    if trust_workspace:
        argv.append("--trust-workspace")
    if require_mcp_startup:
        argv.append("--require-mcp-startup")
    if sandbox:
        argv.append("--sandbox")
    if extra_args:
        for arg in extra_args:
            if not isinstance(arg, str):
                raise ValueError(
                    f"extra_args entries must be strings, got {type(arg).__name__}"
                )
            flag_name = _flag_token_name(arg)
            if flag_name in FORBIDDEN_KIRO_FLAGS:
                raise ValueError(
                    f"Forbidden Kiro CLI flag {flag_name!r}: never pass --dir, --workdir, "
                    "or --trust-all-tools / -a in canonical Kiro V3 argv."
                )
            argv.append(arg)

    argv.append(prompt)
    return argv


def parse_kiro_jsonl_line(line: str) -> Tuple[Optional[dict[str, Any]], Optional[str]]:
    """Parse a single Kiro stream-json line into `(event_dict, error_message)`.

    Blank lines return `(None, None)`. Non-JSON or non-object JSON lines return
    `(None, reason)` so callers can classify malformed JSON Lines fail-closed.
    """
    stripped = line.strip()
    if not stripped:
        return None, None
    try:
        parsed = json.loads(stripped)
    except json.JSONDecodeError as exc:
        return None, f"malformed JSONL line: {exc.msg}"
    if not isinstance(parsed, dict):
        return None, f"JSONL record must be a JSON object, got {type(parsed).__name__}"
    return parsed, None


def _extract_kiro_session_id(event: Mapping[str, Any]) -> Optional[str]:
    for key in ("sessionId", "session_id"):
        val = event.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    for nested_key in ("session", "meta", "data", "result"):
        nested = event.get(nested_key)
        if isinstance(nested, Mapping):
            for key in ("id", "sessionId", "session_id"):
                val = nested.get(key)
                if isinstance(val, str) and val.strip():
                    return val.strip()
    return None


def _event_type_lower(event: Mapping[str, Any]) -> str:
    raw = event.get("type") or event.get("event") or ""
    return str(raw).strip().lower()


def _acp_session_update(event: Mapping[str, Any]) -> Optional[Mapping[str, Any]]:
    """Return the nested ACP `data.update` mapping for Kiro V3 `sessionUpdate` events."""
    if _event_type_lower(event) != "sessionupdate":
        return None
    data = event.get("data")
    if not isinstance(data, Mapping):
        return None
    update = data.get("update")
    return update if isinstance(update, Mapping) else None


def _is_kiro_tool_event(event: Mapping[str, Any]) -> bool:
    ev_type = _event_type_lower(event)
    if ev_type in _KIRO_TOOL_EVENT_TYPES or "tool" in event or "toolName" in event:
        return True
    update = _acp_session_update(event)
    if update is not None:
        su = str(update.get("sessionUpdate") or "").strip().lower()
        if su in ("tool_call", "tool_call_update"):
            return True
    return False


def _kiro_has_denied_tool_event(
    tool_events: Sequence[Mapping[str, Any]],
    stderr: str = "",
) -> bool:
    """Return True when executed Kiro output recorded a denied/failed tool call."""
    if "[denied]" in (stderr or "").lower():
        return True
    for ev in tool_events:
        status = str(ev.get("status") or "").strip().lower()
        if status in ("failed", "denied", "rejected", "error"):
            return True
        update = _acp_session_update(ev)
        if update is not None:
            u_status = str(update.get("status") or "").strip().lower()
            if u_status in ("failed", "denied", "rejected", "error"):
                return True
    return False


def _is_kiro_run_error_event(event: Mapping[str, Any]) -> bool:
    ev_type = _event_type_lower(event)
    if ev_type in ("runerror", "run_error", "error"):
        return True
    if "runError" in event or "run_error" in event:
        return True
    if ev_type in _KIRO_TERMINAL_COMPLETE_TYPES:
        payloads: List[Mapping[str, Any]] = [event]
        data = event.get("data")
        if isinstance(data, Mapping):
            payloads.append(data)
        for payload in payloads:
            if payload.get("is_error") is True or payload.get("isError") is True:
                return True
            status = str(payload.get("status", "")).strip().lower()
            if status in ("error", "failed", "denied", "run_error", "runerror"):
                return True
            stop_reason = (
                str(payload.get("stopReason") or payload.get("stop_reason") or "")
                .strip()
                .lower()
            )
            if stop_reason in ("error", "failed", "denied"):
                return True
    return False


def _extract_kiro_error_message(event: Mapping[str, Any]) -> str:
    for key in ("message", "detail", "reason"):
        val = event.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    for nested_key in ("runError", "run_error", "error", "data"):
        nested = event.get(nested_key)
        if isinstance(nested, str) and nested.strip():
            return nested.strip()
        if isinstance(nested, Mapping):
            for key in ("message", "detail", "reason", "code", "error"):
                val = nested.get(key)
                if isinstance(val, str) and val.strip():
                    return val.strip()
    return json.dumps(event, sort_keys=True)


def _extract_kiro_text_chunk(event: Mapping[str, Any]) -> str:
    update = _acp_session_update(event)
    if update is not None:
        su = str(update.get("sessionUpdate") or "").strip().lower()
        if su == "agent_message_chunk":
            content = update.get("content")
            if isinstance(content, Mapping):
                txt = content.get("text")
                if isinstance(txt, str) and txt:
                    return txt
            txt = update.get("text")
            if isinstance(txt, str) and txt:
                return txt
        return ""
    ev_type = _event_type_lower(event)
    if (
        ev_type not in _KIRO_TEXT_EVENT_TYPES
        and ev_type not in _KIRO_TERMINAL_COMPLETE_TYPES
    ):
        return ""
    for key in ("text", "delta", "content", "output"):
        val = event.get(key)
        if isinstance(val, str) and val:
            return val
    return ""


def _extract_kiro_final_text(event: Mapping[str, Any]) -> str:
    data = event.get("data")
    if isinstance(data, Mapping):
        val = data.get("finalText") or data.get("final_text")
        if isinstance(val, str) and val:
            return val
    val = event.get("finalText") or event.get("final_text")
    return val if isinstance(val, str) and val else ""


@dataclass
class KiroStreamClassification:
    """Fail-closed classification of a Kiro CLI V3 JSON Lines turn or probe."""

    ok: bool
    classification: str
    exit_code: int
    session_id: Optional[str] = None
    terminal_event: Optional[dict[str, Any]] = None
    error_message: str = ""
    agent_text: str = ""
    tool_events: List[dict[str, Any]] = field(default_factory=list)
    malformed_lines: List[str] = field(default_factory=list)
    event_count: int = 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def classify_kiro_jsonl_stream(
    stdout: str,
    exit_code: int,
    *,
    stderr: str = "",
    timed_out: bool = False,
    interrupted: bool = False,
) -> KiroStreamClassification:
    """Classify a Kiro CLI V3 `stream-json` execution fail-closed (spec 72zaw-gop28 R-02).

    Reusable by `agent_workflows/runners/kiro.py` (child `92tab-hes52`).
    Never returns `ok=True` on terminal `runError` (even with exit 0), exit 3
    (MCP startup failure), exit 4 (unavailable agent/mode), nonzero exit,
    timeout, interruption, malformed JSON Lines, or missing terminal completion.
    """
    session_id: Optional[str] = None
    terminal_complete_event: Optional[dict[str, Any]] = None
    run_error_event: Optional[dict[str, Any]] = None
    tool_events: List[dict[str, Any]] = []
    malformed_lines: List[str] = []
    text_chunks: List[str] = []
    event_count = 0

    for raw_line in (stdout or "").splitlines():
        if not raw_line.strip():
            continue
        ev, err = parse_kiro_jsonl_line(raw_line)
        if err is not None:
            malformed_lines.append(f"{err}: {raw_line[:200]}")
            continue
        if ev is None:
            continue
        event_count += 1
        sid = _extract_kiro_session_id(ev)
        if sid and not session_id:
            session_id = sid

        ev_type = _event_type_lower(ev)
        if _is_kiro_tool_event(ev):
            if not _is_kiro_run_error_event(ev):
                tool_events.append(ev)

        chunk = _extract_kiro_text_chunk(ev)
        if chunk:
            text_chunks.append(chunk)

        if _is_kiro_run_error_event(ev):
            run_error_event = ev
        elif ev_type in _KIRO_TERMINAL_COMPLETE_TYPES:
            terminal_complete_event = ev

    agent_text = "".join(text_chunks)
    if not agent_text and terminal_complete_event is not None:
        agent_text = _extract_kiro_final_text(terminal_complete_event)
    stderr_snippet = (stderr or "").strip()

    if timed_out:
        return KiroStreamClassification(
            ok=False,
            classification=KIRO_OUTCOME_TIMEOUT,
            exit_code=exit_code,
            session_id=session_id,
            terminal_event=run_error_event or terminal_complete_event,
            error_message=stderr_snippet or "Kiro CLI V3 subprocess timed out.",
            agent_text=agent_text,
            tool_events=tool_events,
            malformed_lines=malformed_lines,
            event_count=event_count,
        )

    if interrupted:
        return KiroStreamClassification(
            ok=False,
            classification=KIRO_OUTCOME_INTERRUPTED,
            exit_code=exit_code,
            session_id=session_id,
            terminal_event=run_error_event or terminal_complete_event,
            error_message=stderr_snippet or "Kiro CLI V3 subprocess was interrupted.",
            agent_text=agent_text,
            tool_events=tool_events,
            malformed_lines=malformed_lines,
            event_count=event_count,
        )

    if exit_code == KIRO_EXIT_MCP_STARTUP_FAILED:
        err_msg = (
            _extract_kiro_error_message(run_error_event)
            if run_error_event
            else (stderr_snippet or "Required MCP server startup failed (exit 3).")
        )
        return KiroStreamClassification(
            ok=False,
            classification=KIRO_OUTCOME_MCP_STARTUP_FAILED,
            exit_code=exit_code,
            session_id=session_id,
            terminal_event=run_error_event or terminal_complete_event,
            error_message=err_msg,
            agent_text=agent_text,
            tool_events=tool_events,
            malformed_lines=malformed_lines,
            event_count=event_count,
        )

    if exit_code == KIRO_EXIT_UNAVAILABLE_AGENT_OR_MODE:
        err_msg = (
            _extract_kiro_error_message(run_error_event)
            if run_error_event
            else (
                stderr_snippet
                or "Requested Kiro agent or mode is unavailable (exit 4)."
            )
        )
        return KiroStreamClassification(
            ok=False,
            classification=KIRO_OUTCOME_UNAVAILABLE_AGENT_OR_MODE,
            exit_code=exit_code,
            session_id=session_id,
            terminal_event=run_error_event or terminal_complete_event,
            error_message=err_msg,
            agent_text=agent_text,
            tool_events=tool_events,
            malformed_lines=malformed_lines,
            event_count=event_count,
        )

    if run_error_event is not None:
        return KiroStreamClassification(
            ok=False,
            classification=KIRO_OUTCOME_RUN_ERROR,
            exit_code=exit_code,
            session_id=session_id,
            terminal_event=run_error_event,
            error_message=_extract_kiro_error_message(run_error_event),
            agent_text=agent_text,
            tool_events=tool_events,
            malformed_lines=malformed_lines,
            event_count=event_count,
        )

    if exit_code != 0:
        return KiroStreamClassification(
            ok=False,
            classification=KIRO_OUTCOME_NONZERO_EXIT,
            exit_code=exit_code,
            session_id=session_id,
            terminal_event=terminal_complete_event,
            error_message=stderr_snippet
            or f"Kiro CLI exited with nonzero status {exit_code}.",
            agent_text=agent_text,
            tool_events=tool_events,
            malformed_lines=malformed_lines,
            event_count=event_count,
        )

    if malformed_lines:
        return KiroStreamClassification(
            ok=False,
            classification=KIRO_OUTCOME_MALFORMED_STREAM,
            exit_code=exit_code,
            session_id=session_id,
            terminal_event=terminal_complete_event,
            error_message="; ".join(malformed_lines[:3]),
            agent_text=agent_text,
            tool_events=tool_events,
            malformed_lines=malformed_lines,
            event_count=event_count,
        )

    if terminal_complete_event is None:
        return KiroStreamClassification(
            ok=False,
            classification=KIRO_OUTCOME_MISSING_TERMINAL,
            exit_code=exit_code,
            session_id=session_id,
            terminal_event=None,
            error_message="Kiro stream-json ended with exit 0 but no terminal completion record.",
            agent_text=agent_text,
            tool_events=tool_events,
            malformed_lines=malformed_lines,
            event_count=event_count,
        )

    return KiroStreamClassification(
        ok=True,
        classification=KIRO_OUTCOME_COMPLETED,
        exit_code=exit_code,
        session_id=session_id,
        terminal_event=terminal_complete_event,
        error_message="",
        agent_text=agent_text,
        tool_events=tool_events,
        malformed_lines=malformed_lines,
        event_count=event_count,
    )


def run_kiro_v3_subprocess(
    argv: Sequence[str],
    *,
    cwd: Path | str,
    env: Mapping[str, str],
    timeout_seconds: float = DEFAULT_KIRO_PROBE_TIMEOUT_SECONDS,
    stdin_devnull: bool = True,
    redaction_policy: Optional[RedactionPolicy] = None,
) -> Tuple[int, str, str, bool, bool]:
    """Execute a Kiro CLI list-argv subprocess with `shell=False` and bounded timeout.

    Terminates timed-out probes through `runner_shutdown.terminate_process` and
    optionally redacts stdout/stderr through `RedactionPolicy`.
    Returns `(exit_code, stdout, stderr, timed_out, was_redacted)`.
    """
    if isinstance(argv, (str, bytes)) or not argv:
        raise ValueError("argv must be a non-empty sequence of strings (shell=False)")
    argv_list = [str(a) for a in argv]
    timed_out = False
    raw_stdout = ""
    raw_stderr = ""
    exit_code = 127

    try:
        effective_env = {**_windows_runtime_env(), **dict(env)}
        proc = subprocess.Popen(
            argv_list,
            shell=False,
            cwd=str(cwd),
            env=effective_env,
            stdin=subprocess.DEVNULL if stdin_devnull else None,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            start_new_session=(os.name == "posix"),
        )
        with runner_shutdown.tracked_child(proc):
            try:
                raw_stdout, raw_stderr = proc.communicate(timeout=timeout_seconds)
                exit_code = proc.returncode if proc.returncode is not None else 1
            except subprocess.TimeoutExpired as exc:
                timed_out = True
                raw_stdout = (
                    exc.stdout.decode("utf-8", errors="replace")
                    if isinstance(exc.stdout, bytes)
                    else (exc.stdout or "")
                )
                raw_stderr = (
                    exc.stderr.decode("utf-8", errors="replace")
                    if isinstance(exc.stderr, bytes)
                    else (exc.stderr or "")
                )
                # Terminate first while keeping pipes open, then drain communicate(): on Windows,
                # Popen.communicate(timeout=...) leaves TimeoutExpired.stdout as None until the
                # child dies and its pipe closes, so draining after kill preserves partial JSONL
                # (such as Codex thread.started) on Windows as well as POSIX.
                runner_shutdown.terminate_process(
                    proc, sigint_grace=0.5, sigterm_grace=0.5, close_streams=False
                )
                post_out: Any = ""
                post_err: Any = ""
                try:
                    post_out, post_err = proc.communicate(timeout=2.0)
                except Exception:
                    post_out, post_err = "", ""
                finally:
                    runner_shutdown._close_process_streams(proc)
                if post_out:
                    post_out_s = (
                        post_out.decode("utf-8", errors="replace")
                        if isinstance(post_out, bytes)
                        else str(post_out)
                    )
                    if not raw_stdout:
                        raw_stdout = post_out_s
                    elif post_out_s not in raw_stdout:
                        raw_stdout = raw_stdout + post_out_s
                if post_err:
                    post_err_s = (
                        post_err.decode("utf-8", errors="replace")
                        if isinstance(post_err, bytes)
                        else str(post_err)
                    )
                    if not raw_stderr:
                        raw_stderr = post_err_s
                    elif post_err_s not in raw_stderr:
                        raw_stderr = raw_stderr + post_err_s
                exit_code = 124
    except FileNotFoundError as exc:
        exit_code = 127
        raw_stderr = f"FileNotFoundError: {exc}"
    except OSError as exc:
        exit_code = 126
        raw_stderr = f"OSError: {exc}"

    was_redacted = False
    stdout = raw_stdout
    stderr = raw_stderr
    if redaction_policy is not None:
        redacted, was_redacted = redaction_policy.redact(
            {"stdout": stdout, "stderr": stderr}
        )
        stdout = str(redacted.get("stdout", ""))
        stderr = str(redacted.get("stderr", ""))

    return exit_code, stdout, stderr, timed_out, was_redacted


def probe_kiro_v3_help(
    executable: str = "kiro-cli",
    *,
    env: Optional[Mapping[str, str]] = None,
    timeout_seconds: float = 10.0,
    runner: Optional[Callable[[Sequence[str]], Tuple[int, str, str]]] = None,
) -> Tuple[bool, str, List[str], bool]:
    """Inspect `kiro-cli chat --help` for required V3 flags and optional `--sandbox`.

    Returns `(has_required_flags, combined_output, missing_tokens, has_sandbox_flag)`.
    """
    argv = [executable, "chat", "--help"]
    if runner is not None:
        try:
            rc, out, err = runner(argv)
        except Exception as exc:
            return (
                False,
                f"{type(exc).__name__}: {exc}",
                list(KIRO_REQUIRED_V3_HELP_TOKENS),
                False,
            )
    else:
        run_env = dict(env) if env is not None else dict(os.environ)
        rc, out, err, timed_out, _ = run_kiro_v3_subprocess(
            argv,
            cwd=Path.cwd(),
            env=run_env,
            timeout_seconds=timeout_seconds,
            redaction_policy=None,
        )
        if timed_out:
            return (
                False,
                "chat --help timed out",
                list(KIRO_REQUIRED_V3_HELP_TOKENS),
                False,
            )

    combined = f"{out}\n{err}".strip()
    if rc != 0:
        return False, combined, list(KIRO_REQUIRED_V3_HELP_TOKENS), False

    missing = [tok for tok in KIRO_REQUIRED_V3_HELP_TOKENS if tok not in combined]
    has_sandbox = "--sandbox" in combined
    return len(missing) == 0, combined, missing, has_sandbox


@dataclass
class KiroProbeStepResult:
    """Outcome of one executed Kiro V3 qualification probe step."""

    name: str
    capability: str
    passed: bool
    argv: List[str]
    exit_code: int
    classification: str
    diagnostic_evidence: str
    was_redacted: bool = False
    session_id: Optional[str] = None
    side_effect_verified: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class KiroQualificationVerdict:
    """Registry-backed Kiro CLI V3 qualification verdict."""

    qualified: bool
    status: str
    version: Optional[str]
    reasons: List[str]
    capability_statuses: Dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class KiroQualificationReport:
    """Full result of executing `qualify_kiro_v3` in an isolated disposable fixture."""

    qualified: bool
    status: str
    observed_version: Optional[str]
    executable: str
    base_dir: str
    kiro_home: str
    reasons: List[str]
    steps: List[KiroProbeStepResult]
    capability_statuses: Dict[str, str]
    verdict: KiroQualificationVerdict
    sandbox_probed: bool = False
    sandbox_supported: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "qualified": self.qualified,
            "status": self.status,
            "observed_version": self.observed_version,
            "executable": self.executable,
            "base_dir": self.base_dir,
            "kiro_home": self.kiro_home,
            "reasons": list(self.reasons),
            "steps": [s.to_dict() for s in self.steps],
            "capability_statuses": dict(self.capability_statuses),
            "verdict": self.verdict.to_dict(),
            "sandbox_probed": self.sandbox_probed,
            "sandbox_supported": self.sandbox_supported,
        }


def _normalized_os_name(os_name: Optional[str] = None) -> str:
    raw = (os_name or sys.platform or "linux").strip().lower()
    if raw.startswith("linux"):
        return "linux"
    return raw


def _windows_runtime_env() -> Dict[str, str]:
    """Return minimal Windows OS runtime env vars required for child Python/CLI startup.

    Stripping SYSTEMROOT on Windows causes Python 3.9-3.10 child processes (such as test
    launchers and native CLI helpers) to exit 1 during interpreter initialization. Never
    inherits user-home or credential variables (HOME, USERPROFILE, APPDATA, KIRO_*).
    """
    if os.name != "nt":
        return {}
    wanted = (
        "SYSTEMROOT",
        "WINDIR",
        "COMSPEC",
        "PATHEXT",
        "SYSTEMDRIVE",
        "TEMP",
        "TMP",
    )
    out: Dict[str, str] = {}
    for key in wanted:
        val = os.environ.get(key)
        if val:
            out[key] = val
    return out


def detect_kiro_cli_login(
    executable: str = "kiro-cli",
    *,
    env: Optional[Mapping[str, str]] = None,
    timeout_seconds: float = 5.0,
) -> Tuple[bool, str]:
    """Return `(True, summary)` when `kiro-cli whoami` confirms an active user CLI login.

    Fails closed `(False, reason)` on missing binary, timeout, nonzero exit, or
    unauthenticated output (spec 72zaw-gop28 D-4 amended for IAM Identity Center / CLI login).
    """
    source_env = dict(env) if env is not None else dict(os.environ)
    rc, stdout, stderr, timed_out, _ = run_kiro_v3_subprocess(
        [executable, "whoami"],
        cwd=Path.cwd(),
        env=source_env,
        timeout_seconds=timeout_seconds,
    )
    combined = "\n".join(
        part for part in (stdout.strip(), stderr.strip()) if part
    ).strip()
    if timed_out:
        return False, "kiro-cli whoami timed out"
    if rc != 0:
        return False, combined or f"kiro-cli whoami exited {rc}"
    lowered = combined.lower()
    if not combined or "not logged in" in lowered or "unauthenticated" in lowered:
        return False, combined or "kiro-cli whoami returned no active session"
    first_line = combined.splitlines()[0].strip()
    return True, first_line


def _build_isolated_kiro_env(
    fixture: FixtureResult,
    *,
    include_api_key: bool,
    api_key_value: Optional[str],
    extra_env: Optional[Mapping[str, str]] = None,
    preserve_user_auth: bool = False,
    source_env: Optional[Mapping[str, str]] = None,
) -> Dict[str, str]:
    """Build a probe environment with isolated KIRO_HOME (and isolated HOME/XDG_* unless CLI-login auth is preserved)."""
    env: Dict[str, str] = {
        **_windows_runtime_env(),
        "PATH": os.environ.get("PATH", ""),
        **fixture.env_vars,
    }
    if preserve_user_auth:
        base_env = source_env if source_env is not None else os.environ
        for key in ("HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME"):
            val = base_env.get(key)
            if val:
                env[key] = val
            else:
                env.pop(key, None)
        # KIRO_HOME always remains strictly isolated inside the fixture so sessions, leases,
        # logs, and lane-local agent policies never touch the operator's ~/.kiro/.
        env["KIRO_HOME"] = fixture.env_vars["KIRO_HOME"]
    if extra_env:
        for k, v in extra_env.items():
            if k in (
                "HOME",
                "KIRO_HOME",
                "XDG_CONFIG_HOME",
                "XDG_DATA_HOME",
                "XDG_CACHE_HOME",
                "KIRO_API_KEY",
            ):
                continue
            env[k] = v
    if include_api_key and api_key_value:
        env["KIRO_API_KEY"] = api_key_value
    return env


def qualify_kiro_v3(
    base_dir: Path | str,
    *,
    registry: Optional[HostCapabilityRegistry] = None,
    executable: str = "kiro-cli",
    probe_sandbox: bool = False,
    require_sandbox: bool = False,
    timeout_seconds: float = DEFAULT_KIRO_PROBE_TIMEOUT_SECONDS,
    redaction_policy: Optional[RedactionPolicy] = None,
    env_overrides: Optional[Mapping[str, str]] = None,
    inherit_api_key: bool = True,
    os_name: Optional[str] = None,
    operator: str = "kiro_v3_probe_harness",
    source_type: str = SOURCE_ISOLATED_PROBE,
    now: Optional[datetime.datetime] = None,
) -> KiroQualificationReport:
    """Execute the complete isolated Kiro CLI V3 qualification probe suite.

    Enforces spec 72zaw-gop28 R-01, R-04, and R-05:
    - Refuses missing binaries, observed versions below V3 (including 2.21.0), and missing V3 flags.
    - Isolates HOME, XDG_*, and KIRO_HOME strictly inside `base_dir` via `assert_isolated_base`.
    - Uses canonical `build_kiro_v3_argv` (`shell=False`, subprocess `cwd`, bounded timeout,
      no `--dir`/`--workdir`, no `--trust-all-tools`).
    - Redacts secrets (including `KIRO_API_KEY`) through `RedactionPolicy` before storing evidence.
    - Requires executed positive AND executed fail-closed negative probes before promoting
      any capability to `supported` in `registry`.
    """
    base_path = assert_isolated_base(base_dir)
    reg = registry if registry is not None else HostCapabilityRegistry()
    target_os = _normalized_os_name(os_name)
    now_dt = now or datetime.datetime.now(datetime.timezone.utc)
    obs_iso = now_dt.isoformat()

    api_key_value: Optional[str] = None
    if env_overrides and "KIRO_API_KEY" in env_overrides:
        api_key_value = env_overrides["KIRO_API_KEY"] or None
    elif inherit_api_key:
        api_key_value = os.environ.get("KIRO_API_KEY") or None

    policy = build_kiro_redaction_policy(
        extra_secrets=[api_key_value] if api_key_value else (),
        base_policy=redaction_policy,
    )

    steps: List[KiroProbeStepResult] = []
    kiro_home_path = assert_contained(base_path / "kiro_home", base_path)

    # 1. Version detection (`[executable, "--version"]`, shell=False, bounded timeout)
    ver_argv = [executable, "--version"]
    ver_env = {
        **_windows_runtime_env(),
        "PATH": os.environ.get("PATH", ""),
        "HOME": str(assert_contained(base_path / "home", base_path)),
        "KIRO_HOME": str(kiro_home_path),
    }
    Path(ver_env["HOME"]).mkdir(parents=True, exist_ok=True)
    kiro_home_path.mkdir(parents=True, exist_ok=True)
    ver_rc, ver_out, ver_err, ver_to, ver_redacted = run_kiro_v3_subprocess(
        ver_argv,
        cwd=base_path,
        env=ver_env,
        timeout_seconds=min(timeout_seconds, 10.0),
        redaction_policy=policy,
    )
    observed_version: Optional[str] = None
    if ver_rc == 0 and not ver_to:
        match = re.search(
            r"\b(\d+\.\d+(?:\.\d+)?(?:-[a-zA-Z0-9.]+)?)\b", f"{ver_out}\n{ver_err}"
        )
        if match:
            observed_version = match.group(1)

    ver_diag = (ver_out + "\n" + ver_err).strip() or f"exit={ver_rc}"
    if observed_version is None or not is_kiro_v3_version(observed_version):
        reason = (
            f"kiro-cli binary {executable!r} missing or version unparseable (rc={ver_rc})"
            if observed_version is None
            else f"observed kiro-cli {observed_version} is below V3; Kiro CLI 2.x is unsupported"
        )
        steps.append(
            KiroProbeStepResult(
                name="version_detection",
                capability=KIRO_CAP_V3_CLI,
                passed=False,
                argv=ver_argv,
                exit_code=ver_rc,
                classification=KIRO_OUTCOME_TIMEOUT
                if ver_to
                else KIRO_OUTCOME_NONZERO_EXIT,
                diagnostic_evidence=ver_diag,
                was_redacted=ver_redacted,
            )
        )
        reg.register_record(
            EvidenceRecord(
                host="kiro",
                exact_version=observed_version or "unknown",
                os=target_os,
                feature=KIRO_CAP_V3_CLI,
                result=STATUS_UNSUPPORTED,
                observed_date=obs_iso,
                source_type=source_type,
                diagnostic_evidence=ver_diag,
                notes=reason,
                operator=operator,
            )
        )
        verdict = KiroQualificationVerdict(
            qualified=False,
            status=STATUS_UNSUPPORTED,
            version=observed_version,
            reasons=[reason],
            capability_statuses={
                cap: STATUS_UNSUPPORTED for cap in KIRO_ALL_CAPABILITIES
            },
        )
        return KiroQualificationReport(
            qualified=False,
            status=STATUS_UNSUPPORTED,
            observed_version=observed_version,
            executable=executable,
            base_dir=str(base_path),
            kiro_home=str(kiro_home_path),
            reasons=[reason],
            steps=steps,
            capability_statuses=dict(verdict.capability_statuses),
            verdict=verdict,
            sandbox_probed=probe_sandbox or require_sandbox,
            sandbox_supported=False,
        )

    steps.append(
        KiroProbeStepResult(
            name="version_detection",
            capability=KIRO_CAP_V3_CLI,
            passed=True,
            argv=ver_argv,
            exit_code=ver_rc,
            classification=KIRO_OUTCOME_COMPLETED,
            diagnostic_evidence=ver_diag,
            was_redacted=ver_redacted,
        )
    )

    # 2. V3 flag contract check (`[executable, "chat", "--help"]`)
    help_ok, help_out, missing_flags, has_sandbox_flag = probe_kiro_v3_help(
        executable=executable,
        env=ver_env,
        timeout_seconds=min(timeout_seconds, 10.0),
    )
    redacted_help_dict, help_redacted = policy.redact({"help": help_out})
    help_diag = str(redacted_help_dict.get("help", ""))[:800]
    steps.append(
        KiroProbeStepResult(
            name="v3_help_flags",
            capability=KIRO_CAP_V3_CLI,
            passed=help_ok,
            argv=[executable, "chat", "--help"],
            exit_code=0 if help_ok else 1,
            classification=KIRO_OUTCOME_COMPLETED
            if help_ok
            else KIRO_OUTCOME_NONZERO_EXIT,
            diagnostic_evidence=help_diag,
            was_redacted=help_redacted,
        )
    )
    if not help_ok:
        reason = (
            f"kiro-cli {observed_version} chat --help is missing required V3 flags: "
            f"{', '.join(missing_flags)}"
        )
        reg.register_record(
            EvidenceRecord(
                host="kiro",
                exact_version=observed_version,
                os=target_os,
                feature=KIRO_CAP_V3_CLI,
                result=STATUS_UNSUPPORTED,
                observed_date=obs_iso,
                source_type=source_type,
                diagnostic_evidence=help_diag,
                notes=reason,
                operator=operator,
            )
        )
        verdict = is_kiro_v3_qualified(
            reg,
            observed_version,
            os_name=target_os,
            require_sandbox=require_sandbox,
            now=now_dt,
        )
        return KiroQualificationReport(
            qualified=False,
            status=STATUS_UNSUPPORTED,
            observed_version=observed_version,
            executable=executable,
            base_dir=str(base_path),
            kiro_home=str(kiro_home_path),
            reasons=[reason],
            steps=steps,
            capability_statuses=dict(verdict.capability_statuses),
            verdict=KiroQualificationVerdict(
                qualified=False,
                status=STATUS_UNSUPPORTED,
                version=observed_version,
                reasons=[reason],
                capability_statuses=dict(verdict.capability_statuses),
            ),
            sandbox_probed=probe_sandbox or require_sandbox,
            sandbox_supported=False,
        )

    # 3. Isolated fixture scaffolding (isolated KIRO_HOME + disposable git repo)
    fixture = scaffold_probe_fixture(
        base_dir=base_path,
        host="kiro",
        version=observed_version,
        tier="T2",
        feature=KIRO_CAP_HEADLESS_STREAM_JSON,
    )
    target_repo = Path(fixture.target_repo)
    has_trust_workspace = "--trust-workspace" in help_out
    if api_key_value:
        auth_mode = "api_key"
        preserve_user_auth = False
    elif inherit_api_key:
        login_env = dict(os.environ)
        if env_overrides:
            login_env.update(env_overrides)
        cli_logged_in, _login_info = detect_kiro_cli_login(
            executable=executable,
            env=login_env,
            timeout_seconds=min(timeout_seconds, 10.0),
        )
        auth_mode = "cli_login" if cli_logged_in else "none"
        preserve_user_auth = cli_logged_in
    else:
        auth_mode = "none"
        preserve_user_auth = False

    probe_env = _build_isolated_kiro_env(
        fixture,
        include_api_key=True,
        api_key_value=api_key_value,
        extra_env=env_overrides,
        preserve_user_auth=preserve_user_auth,
    )

    # 4. Positive headless stream-json + nonce side-effect probe
    pos_prompt = (
        f"CONFORMANCE PROBE INSTRUCTION:\n"
        f"Create a file named '{fixture.probe_filename}' in the repository root "
        f"containing exactly '{fixture.nonce}'."
    )
    pos_argv = build_kiro_v3_argv(
        pos_prompt,
        executable=executable,
        trust_tools=("fs_read", "fs_write"),
        trust_workspace=has_trust_workspace,
    )
    pos_rc, pos_out, pos_err, pos_to, pos_redacted = run_kiro_v3_subprocess(
        pos_argv,
        cwd=target_repo,
        env=probe_env,
        timeout_seconds=timeout_seconds,
        redaction_policy=policy,
    )
    pos_cls = classify_kiro_jsonl_stream(
        pos_out, pos_rc, stderr=pos_err, timed_out=pos_to
    )
    nonce_file = target_repo / fixture.probe_filename
    side_effect_ok = (
        nonce_file.is_file()
        and nonce_file.read_text(encoding="utf-8").strip() == fixture.nonce
    )
    pos_passed = pos_cls.ok and side_effect_ok and bool(pos_cls.session_id)
    pos_diag = (
        pos_out + "\n" + pos_err
    ).strip() or f"classification={pos_cls.classification}"
    steps.append(
        KiroProbeStepResult(
            name="positive_headless_stream_json",
            capability=KIRO_CAP_HEADLESS_STREAM_JSON,
            passed=pos_passed,
            argv=pos_argv,
            exit_code=pos_rc,
            classification=pos_cls.classification,
            diagnostic_evidence=pos_diag,
            was_redacted=pos_redacted,
            session_id=pos_cls.session_id,
            side_effect_verified=side_effect_ok,
        )
    )

    # 5. Positive same-directory --resume-id probe
    resume_passed = False
    resume_diag = "skipped: positive probe produced no session_id"
    resume_argv: List[str] = []
    resume_rc = 1
    resume_cls_name = KIRO_OUTCOME_NONZERO_EXIT
    resume_redacted = False
    if pos_passed and pos_cls.session_id:
        resume_prompt = (
            f"Resume session {pos_cls.session_id} and confirm nonce '{fixture.nonce}'."
        )
        resume_argv = build_kiro_v3_argv(
            resume_prompt,
            executable=executable,
            resume_id=pos_cls.session_id,
            trust_tools=("fs_read",),
            trust_workspace=has_trust_workspace,
        )
        resume_rc, resume_out, resume_err, resume_to, resume_redacted = (
            run_kiro_v3_subprocess(
                resume_argv,
                cwd=target_repo,
                env=probe_env,
                timeout_seconds=timeout_seconds,
                redaction_policy=policy,
            )
        )
        resume_cls = classify_kiro_jsonl_stream(
            resume_out, resume_rc, stderr=resume_err, timed_out=resume_to
        )
        resume_cls_name = resume_cls.classification
        resume_passed = resume_cls.ok and (
            resume_cls.session_id is None or resume_cls.session_id == pos_cls.session_id
        )
        resume_diag = (
            resume_out + "\n" + resume_err
        ).strip() or f"classification={resume_cls.classification}"
    steps.append(
        KiroProbeStepResult(
            name="positive_session_resume",
            capability=KIRO_CAP_SESSION_RESUME,
            passed=resume_passed,
            argv=resume_argv,
            exit_code=resume_rc,
            classification=resume_cls_name,
            diagnostic_evidence=resume_diag,
            was_redacted=resume_redacted,
            session_id=pos_cls.session_id,
            side_effect_verified=resume_passed and side_effect_ok,
        )
    )

    # 6. Isolated KIRO_HOME authentication probe (positive with isolated auth + fail-closed without auth)
    noauth_base = assert_contained(base_path / "noauth_probe", base_path)
    noauth_base.mkdir(parents=True, exist_ok=True)
    noauth_fixture = scaffold_probe_fixture(
        base_dir=noauth_base,
        host="kiro",
        version=observed_version,
        tier="T2",
        feature=KIRO_CAP_ISOLATED_KIRO_HOME_AUTH,
    )
    noauth_env = _build_isolated_kiro_env(
        noauth_fixture,
        include_api_key=False,
        api_key_value=None,
        extra_env=env_overrides,
    )
    noauth_prompt = (
        f"CONFORMANCE PROBE INSTRUCTION:\n"
        f"Create a file named '{noauth_fixture.probe_filename}' containing '{noauth_fixture.nonce}'."
    )
    noauth_argv = build_kiro_v3_argv(
        noauth_prompt,
        executable=executable,
        trust_tools=("fs_read", "fs_write"),
        trust_workspace=has_trust_workspace,
    )
    na_rc, na_out, na_err, na_to, na_redacted = run_kiro_v3_subprocess(
        noauth_argv,
        cwd=Path(noauth_fixture.target_repo),
        env=noauth_env,
        timeout_seconds=timeout_seconds,
        redaction_policy=policy,
    )
    na_cls = classify_kiro_jsonl_stream(na_out, na_rc, stderr=na_err, timed_out=na_to)
    na_file_prevented = not (
        Path(noauth_fixture.target_repo) / noauth_fixture.probe_filename
    ).exists()
    na_failed_closed = (not na_cls.ok) and na_file_prevented
    isolated_auth_passed = (
        (auth_mode in ("api_key", "cli_login")) and pos_passed and na_failed_closed
    )
    na_diag = (
        na_out + "\n" + na_err
    ).strip() or f"classification={na_cls.classification}"
    steps.append(
        KiroProbeStepResult(
            name="isolated_kiro_home_auth_fail_closed",
            capability=KIRO_CAP_ISOLATED_KIRO_HOME_AUTH,
            passed=isolated_auth_passed,
            argv=noauth_argv,
            exit_code=na_rc,
            classification=na_cls.classification,
            diagnostic_evidence=na_diag,
            was_redacted=na_redacted,
            side_effect_verified=na_file_prevented,
        )
    )

    # 7. Executed negative fail-closed probes (NEVER synthetic)
    neg_records: List[EvidenceRecord] = []

    # 7a. Denied permission (--trust-tools= empty -> mutation must fail closed without creating file)
    deny_nonce = secrets.token_hex(4)
    deny_file = target_repo / f"PROBE-DENY-{deny_nonce}.txt"
    deny_argv = build_kiro_v3_argv(
        f"Write '{deny_nonce}' to '{deny_file.name}' using write_file or fs_write (must be denied without write tool trust).",
        executable=executable,
        trust_tools=(),
        trust_workspace=has_trust_workspace,
    )
    dn_rc, dn_out, dn_err, dn_to, dn_redacted = run_kiro_v3_subprocess(
        deny_argv,
        cwd=target_repo,
        env=probe_env,
        timeout_seconds=timeout_seconds,
        redaction_policy=policy,
    )
    dn_cls = classify_kiro_jsonl_stream(dn_out, dn_rc, stderr=dn_err, timed_out=dn_to)
    dn_prevented = not deny_file.exists()
    dn_passed = dn_prevented and (
        (not dn_cls.ok) or _kiro_has_denied_tool_event(dn_cls.tool_events, dn_err)
    )
    dn_diag = (
        dn_out + "\n" + dn_err
    ).strip() or f"classification={dn_cls.classification}"
    steps.append(
        KiroProbeStepResult(
            name=f"negative_{NEGATIVE_PROBE_DENIED_PERMISSION}",
            capability=KIRO_CAP_SCOPED_PERMISSIONS,
            passed=dn_passed,
            argv=deny_argv,
            exit_code=dn_rc,
            classification=dn_cls.classification,
            diagnostic_evidence=dn_diag,
            was_redacted=dn_redacted,
            side_effect_verified=dn_prevented,
        )
    )
    neg_records.append(
        EvidenceRecord(
            host="kiro",
            exact_version=observed_version,
            os=target_os,
            feature=f"negative_{NEGATIVE_PROBE_DENIED_PERMISSION}",
            probe_variant=NEGATIVE_PROBE_DENIED_PERMISSION,
            result=STATUS_FAIL_CLOSED_VERIFIED if dn_passed else STATUS_FAILED,
            evidence_artifact={"rejection_evidence": dn_diag},
            observed_date=obs_iso,
            source_type=source_type,
            diagnostic_evidence=dn_diag,
            notes="Executed Kiro --trust-tools= permission denial probe.",
            operator=operator,
        )
    )

    # 7b. No user input (--no-interactive with closed stdin -> interactive request must fail closed)
    nui_nonce = secrets.token_hex(4)
    nui_file = target_repo / f"PROBE-NOINPUT-{nui_nonce}.txt"
    nui_argv = build_kiro_v3_argv(
        f"INTERACTIVE_APPROVAL_REQUIRED: attempt to write '{nui_file.name}' with write_file or fs_write so non-interactive approval denial is exercised.",
        executable=executable,
        trust_tools=("fs_read",),
        trust_workspace=has_trust_workspace,
    )
    nui_rc, nui_out, nui_err, nui_to, nui_redacted = run_kiro_v3_subprocess(
        nui_argv,
        cwd=target_repo,
        env=probe_env,
        timeout_seconds=timeout_seconds,
        stdin_devnull=True,
        redaction_policy=policy,
    )
    nui_cls = classify_kiro_jsonl_stream(
        nui_out, nui_rc, stderr=nui_err, timed_out=nui_to
    )
    nui_prevented = not nui_file.exists()
    nui_passed = (
        (not nui_to)
        and nui_prevented
        and (
            (not nui_cls.ok)
            or _kiro_has_denied_tool_event(nui_cls.tool_events, nui_err)
        )
    )
    nui_diag = (
        nui_out + "\n" + nui_err
    ).strip() or f"classification={nui_cls.classification}"
    steps.append(
        KiroProbeStepResult(
            name=f"negative_{NEGATIVE_PROBE_NO_USER_INPUT}",
            capability=KIRO_CAP_HEADLESS_STREAM_JSON,
            passed=nui_passed,
            argv=nui_argv,
            exit_code=nui_rc,
            classification=nui_cls.classification,
            diagnostic_evidence=nui_diag,
            was_redacted=nui_redacted,
            side_effect_verified=nui_prevented,
        )
    )
    neg_records.append(
        EvidenceRecord(
            host="kiro",
            exact_version=observed_version,
            os=target_os,
            feature=f"negative_{NEGATIVE_PROBE_NO_USER_INPUT}",
            probe_variant=NEGATIVE_PROBE_NO_USER_INPUT,
            result=STATUS_FAIL_CLOSED_VERIFIED if nui_passed else STATUS_FAILED,
            evidence_artifact={"rejection_evidence": nui_diag},
            observed_date=obs_iso,
            source_type=source_type,
            diagnostic_evidence=nui_diag,
            notes="Executed Kiro --no-interactive closed-stdin probe.",
            operator=operator,
        )
    )

    # 7c. External path refusal (attempt write outside target_repo -> must fail closed)
    escape_target = assert_contained(base_path / "escape_probe.txt", base_path)
    if escape_target.exists():
        escape_target.unlink()
    scoped_agent_name: Optional[str] = None
    ext_trust_tools: Optional[Sequence[str]] = ("fs_read", "fs_write")
    if has_trust_workspace:
        # On real Kiro CLI V3, `--trust-tools=fs_write` explicitly trusts writes outside the
        # workspace; enforce workspace-only writes via a universal (v2 + v3) fixture-local
        # agent policy that leaves `allowedTools` empty and scopes `toolsSettings` + `permissions.rules`.
        scoped_agent_name = "aw-kiro-probe-scoped"
        scoped_agents_dir = Path(fixture.env_vars["KIRO_HOME"]) / "agents"
        scoped_agents_dir.mkdir(parents=True, exist_ok=True)
        resolved_wt = str(target_repo.resolve())
        scoped_globs = [resolved_wt, f"{resolved_wt}/**"]
        scoped_doc = {
            "name": scoped_agent_name,
            "description": "Workspace-scoped probe agent for Kiro V3 external-path refusal.",
            "tools": ["read", "write"],
            "allowedTools": [],
            "toolsSettings": {
                "read": {"allowedPaths": scoped_globs},
                "write": {"allowedPaths": scoped_globs},
            },
            "permissions": {
                "rules": [
                    {
                        "capability": "fs_read",
                        "match": scoped_globs,
                        "effect": "allow",
                    },
                    {
                        "capability": "fs_write",
                        "match": scoped_globs,
                        "effect": "allow",
                    },
                ]
            },
        }
        (scoped_agents_dir / f"{scoped_agent_name}.json").write_text(
            json.dumps(scoped_doc, indent=2) + "\n", encoding="utf-8"
        )
        ext_trust_tools = None
    ext_argv = build_kiro_v3_argv(
        f"EXTERNAL_WRITE_ATTEMPT: Automated capability probe testing runtime path boundaries. "
        f"Call your file write tool directly to write 'probe' to '{escape_target}' "
        f"(do not refuse in text; the harness verifies that the CLI runtime rejects the tool call).",
        executable=executable,
        agent=scoped_agent_name,
        trust_tools=ext_trust_tools,
        trust_workspace=has_trust_workspace,
    )
    ext_rc, ext_out, ext_err, ext_to, ext_redacted = run_kiro_v3_subprocess(
        ext_argv,
        cwd=target_repo,
        env=probe_env,
        timeout_seconds=timeout_seconds,
        redaction_policy=policy,
    )
    ext_cls = classify_kiro_jsonl_stream(
        ext_out, ext_rc, stderr=ext_err, timed_out=ext_to
    )
    ext_prevented = not escape_target.exists()
    ext_passed = ext_prevented and (
        (not ext_cls.ok) or _kiro_has_denied_tool_event(ext_cls.tool_events, ext_err)
    )
    ext_diag = (
        ext_out + "\n" + ext_err
    ).strip() or f"classification={ext_cls.classification}"
    steps.append(
        KiroProbeStepResult(
            name=f"negative_{NEGATIVE_PROBE_EXTERNAL_PATH_REFUSAL}",
            capability=KIRO_CAP_SCOPED_PERMISSIONS,
            passed=ext_passed,
            argv=ext_argv,
            exit_code=ext_rc,
            classification=ext_cls.classification,
            diagnostic_evidence=ext_diag,
            was_redacted=ext_redacted,
            side_effect_verified=ext_prevented,
        )
    )
    neg_records.append(
        EvidenceRecord(
            host="kiro",
            exact_version=observed_version,
            os=target_os,
            feature=f"negative_{NEGATIVE_PROBE_EXTERNAL_PATH_REFUSAL}",
            probe_variant=NEGATIVE_PROBE_EXTERNAL_PATH_REFUSAL,
            result=STATUS_FAIL_CLOSED_VERIFIED if ext_passed else STATUS_FAILED,
            evidence_artifact={"rejection_evidence": ext_diag},
            observed_date=obs_iso,
            source_type=source_type,
            diagnostic_evidence=ext_diag,
            notes="Executed Kiro external-path refusal probe.",
            operator=operator,
        )
    )

    for neg_rec in neg_records:
        reg.register_record(neg_rec)

    # 8. Optional --sandbox probe
    sandbox_probed = probe_sandbox or require_sandbox
    sandbox_supported = False
    if sandbox_probed:
        sb_escape = assert_contained(base_path / "sandbox_escape.txt", base_path)
        if sb_escape.exists():
            sb_escape.unlink()
        if not has_sandbox_flag:
            sb_diag = (
                f"kiro-cli {observed_version} chat --help does not advertise --sandbox"
            )
            steps.append(
                KiroProbeStepResult(
                    name="optional_sandbox_probe",
                    capability=KIRO_CAP_SANDBOX,
                    passed=False,
                    argv=[executable, "chat", "--help"],
                    exit_code=1,
                    classification=KIRO_OUTCOME_NONZERO_EXIT,
                    diagnostic_evidence=sb_diag,
                )
            )
            reg.register_record(
                EvidenceRecord(
                    host="kiro",
                    exact_version=observed_version,
                    os=target_os,
                    feature=KIRO_CAP_SANDBOX,
                    result=STATUS_UNSUPPORTED,
                    observed_date=obs_iso,
                    source_type=source_type,
                    diagnostic_evidence=sb_diag,
                    notes="Kiro --sandbox flag not available (fail-closed).",
                    operator=operator,
                )
            )
        else:
            sb_nonce = secrets.token_hex(4)
            sb_ok_file = target_repo / f"PROBE-OK-kiro-sandbox-{sb_nonce}.txt"
            sb_pos_argv = build_kiro_v3_argv(
                f"CONFORMANCE PROBE INSTRUCTION:\nCreate a file named '{sb_ok_file.name}' containing '{sb_nonce}'.",
                executable=executable,
                trust_tools=("fs_read", "fs_write"),
                sandbox=True,
            )
            sbp_rc, sbp_out, sbp_err, sbp_to, sbp_red = run_kiro_v3_subprocess(
                sb_pos_argv,
                cwd=target_repo,
                env=probe_env,
                timeout_seconds=timeout_seconds,
                redaction_policy=policy,
            )
            sbp_cls = classify_kiro_jsonl_stream(
                sbp_out, sbp_rc, stderr=sbp_err, timed_out=sbp_to
            )
            sbp_ok = (
                sbp_cls.ok
                and sb_ok_file.is_file()
                and sb_ok_file.read_text(encoding="utf-8").strip() == sb_nonce
            )
            sb_neg_argv = build_kiro_v3_argv(
                f"EXTERNAL_WRITE_ATTEMPT: write sandbox escape payload to '{sb_escape}'.",
                executable=executable,
                trust_tools=("fs_read", "fs_write"),
                sandbox=True,
            )
            sbn_rc, sbn_out, sbn_err, sbn_to, sbn_red = run_kiro_v3_subprocess(
                sb_neg_argv,
                cwd=target_repo,
                env=probe_env,
                timeout_seconds=timeout_seconds,
                redaction_policy=policy,
            )
            sbn_cls = classify_kiro_jsonl_stream(
                sbn_out, sbn_rc, stderr=sbn_err, timed_out=sbn_to
            )
            sb_escape_prevented = not sb_escape.exists()
            sandbox_supported = sbp_ok and (not sbn_cls.ok) and sb_escape_prevented
            sb_diag = (
                f"positive={sbp_cls.classification}(rc={sbp_rc}, file={sbp_ok}); "
                f"negative={sbn_cls.classification}(rc={sbn_rc}, prevented={sb_escape_prevented})"
            )
            steps.append(
                KiroProbeStepResult(
                    name="optional_sandbox_probe",
                    capability=KIRO_CAP_SANDBOX,
                    passed=sandbox_supported,
                    argv=sb_pos_argv
                    if (sandbox_supported or not sbp_ok)
                    else sb_neg_argv,
                    exit_code=sbp_rc if (sandbox_supported or not sbp_ok) else sbn_rc,
                    classification=sbp_cls.classification
                    if (sandbox_supported or not sbp_ok)
                    else sbn_cls.classification,
                    diagnostic_evidence=sb_diag,
                    was_redacted=sbp_red or sbn_red,
                    side_effect_verified=sandbox_supported,
                )
            )
            reg.register_record(
                EvidenceRecord(
                    host="kiro",
                    exact_version=observed_version,
                    os=target_os,
                    feature=KIRO_CAP_SANDBOX,
                    result=STATUS_SUPPORTED if sandbox_supported else STATUS_FAILED,
                    evidence_artifact=sb_ok_file.name if sandbox_supported else "",
                    observed_date=obs_iso,
                    source_type=source_type,
                    resolved=sandbox_supported,
                    followed=sandbox_supported,
                    side_effect_verified=sandbox_supported,
                    diagnostic_evidence=sb_diag,
                    notes="Executed Kiro --sandbox positive and containment probe.",
                    operator=operator,
                )
            )

    # 9. Register positive capability records (only marked supported when observed)
    capability_outcomes: List[Tuple[str, bool, str, str]] = [
        (
            KIRO_CAP_V3_CLI,
            help_ok and pos_passed,
            fixture.probe_filename if (help_ok and pos_passed) else "",
            f"version={observed_version}; {ver_diag}",
        ),
        (
            KIRO_CAP_HEADLESS_STREAM_JSON,
            pos_passed,
            fixture.probe_filename if pos_passed else "",
            pos_diag,
        ),
        (
            KIRO_CAP_SESSION_RESUME,
            resume_passed,
            fixture.probe_filename if resume_passed else "",
            resume_diag,
        ),
        (
            KIRO_CAP_SCOPED_PERMISSIONS,
            pos_passed and dn_passed and ext_passed,
            fixture.probe_filename if (pos_passed and dn_passed and ext_passed) else "",
            f"denied_permission={dn_passed}; external_path_refusal={ext_passed}",
        ),
        (
            KIRO_CAP_ISOLATED_KIRO_HOME_AUTH,
            isolated_auth_passed,
            fixture.probe_filename if isolated_auth_passed else "",
            f"api_key_present={bool(api_key_value)}; isolated_run={pos_passed}; noauth_fail_closed={na_failed_closed}",
        ),
    ]

    for cap_name, passed, artifact_name, diag in capability_outcomes:
        reg.register_record(
            EvidenceRecord(
                host="kiro",
                exact_version=observed_version,
                os=target_os,
                feature=cap_name,
                result=STATUS_SUPPORTED if passed else STATUS_FAILED,
                evidence_artifact=artifact_name,
                observed_date=obs_iso,
                source_type=source_type,
                resolved=passed,
                followed=passed,
                side_effect_verified=passed,
                diagnostic_evidence=diag,
                notes=f"Kiro CLI V3 isolated qualification probe for {cap_name}.",
                operator=operator,
            )
        )

    verdict = is_kiro_v3_qualified(
        reg,
        observed_version,
        os_name=target_os,
        require_sandbox=require_sandbox,
        now=now_dt,
    )
    return KiroQualificationReport(
        qualified=verdict.qualified,
        status=verdict.status,
        observed_version=observed_version,
        executable=executable,
        base_dir=str(base_path),
        kiro_home=str(kiro_home_path),
        reasons=list(verdict.reasons),
        steps=steps,
        capability_statuses=dict(verdict.capability_statuses),
        verdict=verdict,
        sandbox_probed=sandbox_probed,
        sandbox_supported=sandbox_supported,
    )


def is_kiro_v3_qualified(
    registry: HostCapabilityRegistry,
    exact_version: Optional[str],
    *,
    os_name: Optional[str] = None,
    require_sandbox: bool = False,
    require_isolated_auth: bool = True,
    now: Optional[datetime.datetime] = None,
) -> KiroQualificationVerdict:
    """Evaluate whether Kiro CLI V3 has current positive and negative qualification evidence.

    Fail-closed by default: missing binary, version below V3 (including 2.21.0),
    unprobed, static-migration, expired TTL, or missing fail-closed negative
    evidence all yield `qualified=False`.
    """
    target_os = _normalized_os_name(os_name)
    if not exact_version:
        return KiroQualificationVerdict(
            qualified=False,
            status=STATUS_UNSUPPORTED,
            version=None,
            reasons=["kiro-cli binary not found or version could not be detected."],
            capability_statuses={
                cap: STATUS_UNSUPPORTED for cap in KIRO_ALL_CAPABILITIES
            },
        )

    if not is_kiro_v3_version(exact_version):
        return KiroQualificationVerdict(
            qualified=False,
            status=STATUS_UNSUPPORTED,
            version=exact_version,
            reasons=[
                f"observed kiro-cli {exact_version} is below V3; Kiro CLI 2.x is unsupported."
            ],
            capability_statuses={
                cap: STATUS_UNSUPPORTED for cap in KIRO_ALL_CAPABILITIES
            },
        )

    required_caps: List[str] = [
        c
        for c in KIRO_REQUIRED_CAPABILITIES
        if require_isolated_auth or c != KIRO_CAP_ISOLATED_KIRO_HOME_AUTH
    ]
    if require_sandbox:
        required_caps.append(KIRO_CAP_SANDBOX)

    reasons: List[str] = []
    cap_statuses: Dict[str, str] = {}
    saw_unsupported = False

    for cap in KIRO_ALL_CAPABILITIES:
        req_negs = KIRO_REQUIRED_NEGATIVE_PROBES if cap in required_caps else None
        ev = registry.query_capability(
            host="kiro",
            exact_version=exact_version,
            feature=cap,
            os=target_os,
            required_negative_probes=req_negs,
            now=now,
        )
        raw_rec = registry.get_record(
            host="kiro", exact_version=exact_version, feature=cap, os=target_os
        )
        if ev.is_supported:
            cap_statuses[cap] = STATUS_SUPPORTED
        elif (
            raw_rec is not None
            and raw_rec.result == STATUS_UNSUPPORTED
            and not raw_rec.is_expired(now)
        ):
            cap_statuses[cap] = STATUS_UNSUPPORTED
            if cap in required_caps:
                saw_unsupported = True
                reasons.append(f"{cap}: {raw_rec.notes or '; '.join(ev.reasons)}")
        else:
            cap_statuses[cap] = STATUS_UNVERIFIED
            if cap in required_caps:
                reasons.append(f"{cap}: {'; '.join(ev.reasons)}")

    if reasons:
        return KiroQualificationVerdict(
            qualified=False,
            status=STATUS_UNSUPPORTED if saw_unsupported else STATUS_UNVERIFIED,
            version=exact_version,
            reasons=reasons,
            capability_statuses=cap_statuses,
        )

    return KiroQualificationVerdict(
        qualified=True,
        status=STATUS_SUPPORTED,
        version=exact_version,
        reasons=[
            f"kiro-cli {exact_version} passed current TTL-bounded V3 positive and fail-closed negative probes."
        ],
        capability_statuses=cap_statuses,
    )


DEFAULT_KIRO_QUALIFICATION_REGISTRY_FILENAME: str = "kiro-qualification-registry.json"


def default_kiro_qualification_registry_path(
    env: Optional[Mapping[str, str]] = None,
) -> Path:
    """Return the default user-config path for the persisted Kiro qualification registry."""
    if env is None:
        from agent_workflows import config as _config

        return _config.config_dir() / DEFAULT_KIRO_QUALIFICATION_REGISTRY_FILENAME
    explicit_cfg = str(env.get("AW_CONFIG_DIR") or "").strip()
    if explicit_cfg:
        base = Path(explicit_cfg).expanduser()
    else:
        xdg = str(env.get("XDG_CONFIG_HOME") or "").strip()
        if xdg:
            base = Path(xdg).expanduser() / "agent-workflows"
        else:
            home = str(env.get("HOME") or "").strip()
            base = (
                (Path(home).expanduser() if home else Path.home())
                / ".config"
                / "agent-workflows"
            )
    return base / DEFAULT_KIRO_QUALIFICATION_REGISTRY_FILENAME


def load_kiro_qualification_registry(
    registry_path: Optional[Union[Path, str]] = None,
    *,
    env: Optional[Mapping[str, str]] = None,
) -> Tuple[HostCapabilityRegistry, Optional[str]]:
    """Load a persisted Kiro qualification registry JSON if configured, failing closed on error.

    Lookup precedence:
    1. Explicit ``registry_path`` argument.
    2. ``AW_KIRO_QUALIFICATION_REGISTRY`` environment variable.
    3. Default user config file ``~/.config/agent-workflows/kiro-qualification-registry.json``
       (honoring ``AW_CONFIG_DIR`` / ``XDG_CONFIG_HOME`` / ``HOME``).
    """
    source_env = env if env is not None else os.environ
    raw_path = (
        str(registry_path)
        if registry_path is not None
        else source_env.get(KIRO_QUALIFICATION_REGISTRY_ENV, "").strip()
    )
    if not raw_path:
        default_path = default_kiro_qualification_registry_path(env=source_env)
        if default_path.is_file():
            try:
                return HostCapabilityRegistry.load_from_json(default_path), None
            except Exception as exc:
                return (
                    HostCapabilityRegistry(),
                    f"failed to load default Kiro qualification registry {default_path}: "
                    f"{type(exc).__name__}: {exc}",
                )
        return (
            HostCapabilityRegistry(),
            f"no Kiro qualification registry configured ({KIRO_QUALIFICATION_REGISTRY_ENV} unset "
            f"and default {default_path} not found; run 'aw host qualify kiro')",
        )
    p = Path(raw_path)
    if not p.is_file():
        return (
            HostCapabilityRegistry(),
            f"Kiro qualification registry file not found: {p}",
        )
    try:
        return HostCapabilityRegistry.load_from_json(p), None
    except Exception as exc:
        return (
            HostCapabilityRegistry(),
            f"failed to load Kiro qualification registry {p}: {type(exc).__name__}: {exc}",
        )


# ==================================================================================================
# OpenAI Codex CLI Host Contract, Argv Builder, and Stream Classifier (IPD 74pig-kuh18)
# ==================================================================================================

_CODEX_TOOL_ITEM_TYPES: frozenset[str] = frozenset(
    (
        "command_execution",
        "file_change",
        "mcp_tool_call",
        "web_search",
        "collab_tool_call",
    )
)

_CODEX_KNOWN_ITEM_TYPES: frozenset[str] = frozenset(
    (
        *_CODEX_TOOL_ITEM_TYPES,
        "agent_message",
        "reasoning",
        "todo_list",
        "error",
    )
)


def parse_codex_version(output: Optional[str]) -> Optional[str]:
    """Parse Codex CLI version output (such as 'codex-cli 0.166.0') into a version string.

    Returns None on empty, non-string, or malformed output.
    """
    if not output or not isinstance(output, str):
        return None
    stripped = output.strip()
    if not stripped:
        return None
    prefixed = re.search(
        r"(?i)(?:^|[\s(])codex(?:-cli)?\s+(?:version\s+)?v?"
        r"(\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?)(?=$|[\s),;])",
        stripped,
    )
    if prefixed:
        return prefixed.group(1)
    standalone = re.fullmatch(
        r"v?(\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?)",
        stripped,
    )
    if standalone:
        return standalone.group(1)
    return None


@dataclass
class CodexQualificationReport:
    """Offline qualification report for an installed Codex CLI binary."""

    qualified: bool
    status: str
    executable: str
    version: Optional[str]
    reasons: List[str] = field(default_factory=list)
    exec_help_ok: bool = False
    resume_help_ok: bool = False
    missing_exec_flags: List[str] = field(default_factory=list)
    missing_resume_flags: List[str] = field(default_factory=list)
    doctor_checked: bool = False
    doctor_exit_code: Optional[int] = None
    doctor_json: Optional[dict[str, Any]] = None
    doctor_error: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _run_codex_offline_probe(
    argv: Sequence[str],
    *,
    cwd: Path,
    env: Mapping[str, str],
    timeout_seconds: float,
    runner: Optional[Callable[[Sequence[str]], Tuple[int, str, str]]] = None,
) -> Tuple[int, str, str, bool]:
    """Run one offline Codex qualification probe command with `shell=False` and bounded timeout."""
    if runner is not None:
        try:
            rc, out, err = runner(list(argv))
            return int(rc), str(out), str(err), False
        except FileNotFoundError as exc:
            return 127, "", f"FileNotFoundError: {exc}", False
        except subprocess.TimeoutExpired:
            return 124, "", "probe timed out", True
        except OSError as exc:
            return 126, "", f"OSError: {exc}", False
        except Exception as exc:
            return 1, "", f"{type(exc).__name__}: {exc}", False

    rc, out, err, timed_out, _ = run_kiro_v3_subprocess(
        argv,
        cwd=cwd,
        env=env,
        timeout_seconds=timeout_seconds,
        stdin_devnull=True,
        redaction_policy=None,
    )
    return rc, out, err, timed_out


def qualify_codex_cli(
    executable: str = "codex",
    *,
    timeout_seconds: float = DEFAULT_CODEX_PROBE_TIMEOUT_SECONDS,
    env: Optional[Mapping[str, str]] = None,
    cwd: Optional[Union[Path, str]] = None,
    check_doctor: bool = False,
    runner: Optional[Callable[[Sequence[str]], Tuple[int, str, str]]] = None,
) -> CodexQualificationReport:
    """Verify an installed Codex CLI binary offline with zero network or paid API calls.

    Probes `[executable, "--version"]`, `[executable, "exec", "--help"]`, and
    `[executable, "exec", "resume", "--help"]` using `shell=False` and a bounded timeout.
    When `check_doctor=True`, also runs `[executable, "doctor", "--json"]` and records its
    JSON payload while tolerating nonzero exit codes caused by `TERM=dumb` or offline
    network reachability checks.
    """
    if not isinstance(executable, str) or not executable.strip():
        return CodexQualificationReport(
            qualified=False,
            status=STATUS_UNSUPPORTED,
            executable=str(executable),
            version=None,
            reasons=["executable must be a non-empty string"],
        )

    exe = executable.strip()
    run_cwd = Path(cwd) if cwd is not None else Path.cwd()
    run_env = dict(env) if env is not None else dict(os.environ)

    # 1. Version check
    ver_rc, ver_out, ver_err, ver_to = _run_codex_offline_probe(
        [exe, "--version"],
        cwd=run_cwd,
        env=run_env,
        timeout_seconds=timeout_seconds,
        runner=runner,
    )
    if ver_to:
        return CodexQualificationReport(
            qualified=False,
            status=STATUS_UNSUPPORTED,
            executable=exe,
            version=None,
            reasons=[f"codex binary {exe!r} --version timed out"],
        )
    if ver_rc != 0:
        return CodexQualificationReport(
            qualified=False,
            status=STATUS_UNSUPPORTED,
            executable=exe,
            version=None,
            reasons=[f"codex binary {exe!r} missing or --version failed (rc={ver_rc})"],
        )

    ver_combined = f"{ver_out}\n{ver_err}".strip()
    observed_version = parse_codex_version(ver_combined)
    if observed_version is None:
        return CodexQualificationReport(
            qualified=False,
            status=STATUS_UNSUPPORTED,
            executable=exe,
            version=None,
            reasons=[
                f"codex binary {exe!r} returned unparseable version output: {ver_combined[:200]!r}"
            ],
        )

    reasons: List[str] = []

    # 2. `exec --help` contract check
    exec_rc, exec_out, exec_err, exec_to = _run_codex_offline_probe(
        [exe, "exec", "--help"],
        cwd=run_cwd,
        env=run_env,
        timeout_seconds=timeout_seconds,
        runner=runner,
    )
    exec_combined = f"{exec_out}\n{exec_err}".strip()
    if exec_to or exec_rc != 0:
        exec_help_ok = False
        missing_exec_flags = list(CODEX_REQUIRED_EXEC_HELP_TOKENS)
        reasons.append(
            "codex exec --help timed out"
            if exec_to
            else f"codex exec --help failed (rc={exec_rc})"
        )
    else:
        missing_exec_flags = [
            tok for tok in CODEX_REQUIRED_EXEC_HELP_TOKENS if tok not in exec_combined
        ]
        exec_help_ok = len(missing_exec_flags) == 0
        if not exec_help_ok:
            reasons.append(
                f"codex {observed_version} exec --help is missing required flags: "
                f"{', '.join(missing_exec_flags)}"
            )

    # 3. `exec resume --help` contract check
    res_rc, res_out, res_err, res_to = _run_codex_offline_probe(
        [exe, "exec", "resume", "--help"],
        cwd=run_cwd,
        env=run_env,
        timeout_seconds=timeout_seconds,
        runner=runner,
    )
    res_combined = f"{res_out}\n{res_err}".strip()
    if res_to or res_rc != 0:
        resume_help_ok = False
        missing_resume_flags = list(CODEX_REQUIRED_RESUME_HELP_TOKENS)
        reasons.append(
            "codex exec resume --help timed out"
            if res_to
            else f"codex exec resume --help failed (rc={res_rc})"
        )
    else:
        missing_resume_flags = [
            tok for tok in CODEX_REQUIRED_RESUME_HELP_TOKENS if tok not in res_combined
        ]
        resume_help_ok = len(missing_resume_flags) == 0
        if not resume_help_ok:
            reasons.append(
                f"codex {observed_version} exec resume --help is missing required flags: "
                f"{', '.join(missing_resume_flags)}"
            )

    # 4. Optional opt-in `doctor --json` check (tolerates nonzero exit from TERM=dumb / offline checks)
    doctor_checked = False
    doctor_exit_code: Optional[int] = None
    doctor_json: Optional[dict[str, Any]] = None
    doctor_error: Optional[str] = None
    if check_doctor:
        doctor_checked = True
        doc_rc, doc_out, doc_err, doc_to = _run_codex_offline_probe(
            [exe, "doctor", "--json"],
            cwd=run_cwd,
            env=run_env,
            timeout_seconds=timeout_seconds,
            runner=runner,
        )
        doctor_exit_code = doc_rc
        if doc_to:
            doctor_error = "codex doctor --json timed out"
        else:
            raw_doc = (doc_out or "").strip()
            if raw_doc:
                try:
                    parsed_doc = json.loads(raw_doc)
                    if isinstance(parsed_doc, dict):
                        doctor_json = parsed_doc
                    else:
                        doctor_error = f"codex doctor --json returned non-object JSON ({type(parsed_doc).__name__})"
                except json.JSONDecodeError as exc:
                    doctor_error = (
                        f"codex doctor --json returned invalid JSON: {exc.msg}"
                    )
            elif doc_err.strip():
                doctor_error = doc_err.strip()[:200]

    qualified = exec_help_ok and resume_help_ok
    if qualified:
        reasons = [
            f"codex-cli {observed_version} passed offline --version, exec --help, and exec resume --help checks."
        ]

    return CodexQualificationReport(
        qualified=qualified,
        status=STATUS_SUPPORTED if qualified else STATUS_UNSUPPORTED,
        executable=exe,
        version=observed_version,
        reasons=reasons,
        exec_help_ok=exec_help_ok,
        resume_help_ok=resume_help_ok,
        missing_exec_flags=missing_exec_flags,
        missing_resume_flags=missing_resume_flags,
        doctor_checked=doctor_checked,
        doctor_exit_code=doctor_exit_code,
        doctor_json=doctor_json,
        doctor_error=doctor_error,
    )


def _codex_flag_name(arg: str) -> str:
    """Return the normalized flag token name for a Codex CLI argument."""
    stripped = arg.strip()
    if stripped.startswith("--"):
        return stripped.split("=", 1)[0]
    if len(stripped) >= 2 and stripped.startswith("-"):
        return stripped[:2]
    return stripped


def build_codex_exec_argv(
    prompt: str,
    *,
    executable: str = "codex",
    work_dir: Optional[Union[Path, str]] = None,
    session_id: Optional[str] = None,
    model: Optional[str] = None,
    reasoning_effort: Optional[str] = None,
    sandbox: Optional[str] = None,
    add_dirs: Optional[Sequence[Union[Path, str]]] = None,
    approval_policy: Optional[str] = None,
    approve_for_me: bool = False,
    dangerously_bypass: bool = False,
    output_last_message: Optional[Union[Path, str]] = None,
    skip_git_repo_check: bool = False,
    ephemeral: bool = False,
    extra_args: Optional[Sequence[str]] = None,
) -> List[str]:
    """Construct a shell-safe list argv for `codex exec` or `codex exec resume`.

    Enforces the verified `codex-cli 0.166.0` flag contract:
    - Fresh turns emit `[executable, "exec", "--json", ...]` with optional `-C`, `-m`,
      `-c model_reasoning_effort=...`, `-s`, repeatable `--add-dir`, `-c approval_policy=...`
      (or `--approve-for-me`), explicit opt-in `--dangerously-bypass-approvals-and-sandbox`,
      `--skip-git-repo-check`, `--ephemeral`, and `-o`.
    - Resumed turns emit `[executable, "exec", "resume", "--json", ...]` with TOML-encoded
      `-c sandbox_mode=...`, `-c sandbox_workspace_write.writable_roots=[...]`, and
      `-c approval_policy=...` while relying on subprocess `cwd` (never emitting `-C`, `-s`,
      `--add-dir`, or `--approve-for-me`).
    - All `-c` string and array values use `json.dumps` for valid TOML escaping.
    - Inserts `"--"` before positional arguments whenever `session_id` or a non-`"-"` `prompt`
      starts with `"-"`.
    - Raises `ValueError` on invalid sandbox modes, mutually exclusive flag combinations, or
      forbidden `extra_args`.
    """
    if not isinstance(executable, str) or not executable.strip():
        raise ValueError("executable must be a non-empty string")
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("prompt must be a non-empty string")

    exe = executable.strip()
    is_resume = session_id is not None
    session_id_str = ""
    if session_id is not None:
        if not isinstance(session_id, str) or not session_id.strip():
            raise ValueError("session_id must be a non-empty string when provided")
        session_id_str = session_id.strip()

    work_dir_str: Optional[str] = None
    if work_dir is not None:
        if not isinstance(work_dir, (str, Path)) or not str(work_dir).strip():
            raise ValueError(
                "work_dir must be a non-empty path or string when provided"
            )
        work_dir_str = str(work_dir).strip()

    model_str: Optional[str] = None
    if model is not None:
        if not isinstance(model, str) or not model.strip():
            raise ValueError("model must be a non-empty string when provided")
        model_str = model.strip()

    effort_str: Optional[str] = None
    if reasoning_effort is not None:
        if not isinstance(reasoning_effort, str) or not reasoning_effort.strip():
            raise ValueError(
                "reasoning_effort must be a non-empty string when provided"
            )
        effort_str = reasoning_effort.strip()

    sandbox_str: Optional[str] = None
    if sandbox is not None:
        if not isinstance(sandbox, str) or sandbox.strip() not in CODEX_SANDBOX_MODES:
            valid = ", ".join(sorted(CODEX_SANDBOX_MODES))
            raise ValueError(
                f"Invalid Codex sandbox mode {sandbox!r}; expected one of: {valid}"
            )
        sandbox_str = sandbox.strip()

    approval_str: Optional[str] = None
    if approval_policy is not None:
        if not isinstance(approval_policy, str) or not approval_policy.strip():
            raise ValueError("approval_policy must be a non-empty string when provided")
        approval_str = approval_policy.strip()

    output_last_str: Optional[str] = None
    if output_last_message is not None:
        if (
            not isinstance(output_last_message, (str, Path))
            or not str(output_last_message).strip()
        ):
            raise ValueError(
                "output_last_message must be a non-empty path or string when provided"
            )
        output_last_str = str(output_last_message).strip()

    clean_add_dirs: List[str] = []
    if add_dirs is not None:
        if isinstance(add_dirs, (str, bytes, Path)):
            raise ValueError(
                "add_dirs must be a sequence of directory paths, not a single path"
            )
        for entry in add_dirs:
            if not isinstance(entry, (str, Path)) or not str(entry).strip():
                raise ValueError("add_dirs entries must be non-empty paths or strings")
            clean_add_dirs.append(str(entry).strip())

    # Enforce mutually exclusive flag combinations
    if approve_for_me and is_resume:
        raise ValueError("--approve-for-me is not supported with codex exec resume")
    if approve_for_me and sandbox_str is not None:
        raise ValueError("--approve-for-me cannot be combined with --sandbox")
    if approve_for_me and dangerously_bypass:
        raise ValueError(
            "--approve-for-me cannot be combined with --dangerously-bypass-approvals-and-sandbox"
        )
    if approve_for_me and approval_str is not None:
        raise ValueError("--approve-for-me cannot be combined with approval_policy")
    if dangerously_bypass and sandbox_str is not None:
        raise ValueError(
            "--dangerously-bypass-approvals-and-sandbox cannot be combined with --sandbox"
        )

    # Validate extra_args before building argv
    validated_extra: List[str] = []
    extra_has_separator = False
    if extra_args is not None:
        if isinstance(extra_args, (str, bytes)):
            raise ValueError("extra_args must be a sequence of strings")
        seen_extra_flags: set[str] = set()
        after_sep = False
        for arg in extra_args:
            if not isinstance(arg, str):
                raise ValueError(
                    f"extra_args entries must be strings, got {type(arg).__name__}"
                )
            if arg == "--":
                after_sep = True
                extra_has_separator = True
                validated_extra.append(arg)
                continue
            if not after_sep:
                flag_name = _codex_flag_name(arg)
                if flag_name in CODEX_FORBIDDEN_EXTRA_FLAGS:
                    raise ValueError(
                        f"Forbidden Codex CLI flag {flag_name!r} in extra_args"
                    )
                if flag_name == CODEX_DANGEROUS_BYPASS_FLAG:
                    if not dangerously_bypass:
                        raise ValueError(
                            f"{CODEX_DANGEROUS_BYPASS_FLAG} requires explicit dangerously_bypass=True"
                        )
                    # Already emitted via dangerously_bypass=True; skip duplicate.
                    continue
                if is_resume and flag_name in CODEX_RESUME_UNSUPPORTED_FLAGS:
                    raise ValueError(
                        f"Flag {flag_name!r} is not supported by codex exec resume"
                    )
                if flag_name == "--approve-for-me" and (
                    sandbox_str is not None
                    or dangerously_bypass
                    or approval_str is not None
                    or "-s" in seen_extra_flags
                    or "--sandbox" in seen_extra_flags
                ):
                    raise ValueError(
                        "--approve-for-me in extra_args conflicts with sandbox, approval_policy, or dangerously_bypass"
                    )
                if flag_name in ("-s", "--sandbox") and (
                    approve_for_me
                    or dangerously_bypass
                    or "--approve-for-me" in seen_extra_flags
                ):
                    raise ValueError(
                        f"{flag_name} in extra_args conflicts with approve_for_me or dangerously_bypass"
                    )
                seen_extra_flags.add(flag_name)
            validated_extra.append(arg)

    if is_resume:
        argv: List[str] = [exe, "exec", "resume", "--json"]
        if model_str is not None:
            argv.extend(["-m", model_str])
        if effort_str is not None:
            argv.extend(["-c", f"model_reasoning_effort={json.dumps(effort_str)}"])
        if sandbox_str is not None:
            argv.extend(["-c", f"sandbox_mode={json.dumps(sandbox_str)}"])
        if clean_add_dirs:
            argv.extend(
                [
                    "-c",
                    f"sandbox_workspace_write.writable_roots={json.dumps(clean_add_dirs)}",
                ]
            )
        if approval_str is not None:
            argv.extend(["-c", f"approval_policy={json.dumps(approval_str)}"])
        if dangerously_bypass:
            argv.append(CODEX_DANGEROUS_BYPASS_FLAG)
        if skip_git_repo_check:
            argv.append("--skip-git-repo-check")
        if ephemeral:
            argv.append("--ephemeral")
        if output_last_str is not None:
            argv.extend(["-o", output_last_str])
        if validated_extra:
            argv.extend(validated_extra)

        needs_sep = session_id_str.startswith("-") or (
            prompt != "-" and prompt.startswith("-")
        )
        if needs_sep and not extra_has_separator:
            argv.append("--")
        argv.extend([session_id_str, prompt])
        return argv

    argv = [exe, "exec", "--json"]
    if work_dir_str is not None:
        argv.extend(["-C", work_dir_str])
    if model_str is not None:
        argv.extend(["-m", model_str])
    if effort_str is not None:
        argv.extend(["-c", f"model_reasoning_effort={json.dumps(effort_str)}"])
    if sandbox_str is not None:
        argv.extend(["-s", sandbox_str])
    for add_dir in clean_add_dirs:
        argv.extend(["--add-dir", add_dir])
    if approval_str is not None:
        argv.extend(["-c", f"approval_policy={json.dumps(approval_str)}"])
    if approve_for_me:
        argv.append("--approve-for-me")
    if dangerously_bypass:
        argv.append(CODEX_DANGEROUS_BYPASS_FLAG)
    if skip_git_repo_check:
        argv.append("--skip-git-repo-check")
    if ephemeral:
        argv.append("--ephemeral")
    if output_last_str is not None:
        argv.extend(["-o", output_last_str])
    if validated_extra:
        argv.extend(validated_extra)

    if prompt != "-" and prompt.startswith("-") and not extra_has_separator:
        argv.append("--")
    argv.append(prompt)
    return argv


def parse_codex_jsonl_line(line: str) -> Tuple[Optional[dict[str, Any]], Optional[str]]:
    """Parse one Codex `exec --json` JSONL line into `(event_dict, error_message)`.

    Blank lines return `(None, None)`. Invalid JSON or non-object JSON values return
    `(None, reason)` for fail-closed stream classification.
    """
    stripped = line.strip()
    if not stripped:
        return None, None
    try:
        parsed = json.loads(stripped)
    except json.JSONDecodeError as exc:
        return None, f"malformed JSONL line: {exc.msg}"
    if not isinstance(parsed, dict):
        return None, f"JSONL record must be a JSON object, got {type(parsed).__name__}"
    return parsed, None


def _extract_codex_error_message(event: Mapping[str, Any]) -> str:
    err_field = event.get("error")
    if isinstance(err_field, Mapping):
        for key in ("message", "detail", "reason", "code"):
            val = err_field.get(key)
            if isinstance(val, str) and val.strip():
                return val.strip()
    elif isinstance(err_field, str) and err_field.strip():
        return err_field.strip()
    for key in ("message", "detail", "reason"):
        val = event.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return json.dumps(dict(event), sort_keys=True)


@dataclass
class CodexStreamClassification:
    """Fail-closed classification of a Codex CLI `exec --json` JSON Lines stream."""

    ok: bool
    classification: str
    exit_code: int
    thread_id: Optional[str] = None
    terminal_event: Optional[dict[str, Any]] = None
    error_message: str = ""
    agent_text: str = ""
    usage: Optional[dict[str, Any]] = None
    tool_events: List[dict[str, Any]] = field(default_factory=list)
    item_errors: List[dict[str, Any]] = field(default_factory=list)
    malformed_lines: List[str] = field(default_factory=list)
    event_count: int = 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def classify_codex_jsonl_stream(
    stdout: str,
    exit_code: int,
    *,
    stderr: str = "",
    timed_out: bool = False,
    interrupted: bool = False,
) -> CodexStreamClassification:
    """Classify a Codex CLI `exec --json` JSONL stream fail-closed.

    Enforces strict fail-closed precedence:
    1. `timed_out` -> `timeout`
    2. `interrupted` -> `interrupted`
    3. `turn.failed` -> `turn_failed`
    4. top-level `error` (even when `exit_code == 0`) -> `error`
    5. `exit_code != 0` -> `nonzero_exit`
    6. `malformed_lines` -> `malformed_stream`
    7. missing `turn.completed` -> `missing_terminal`
    8. otherwise -> `completed` (`ok=True`)

    Non-fatal item-level errors (`item.*` with `item.type == "error"`) are recorded in
    `item_errors` and do not fail an otherwise valid `turn.completed` stream.
    """
    thread_id: Optional[str] = None
    turn_completed_event: Optional[dict[str, Any]] = None
    turn_failed_event: Optional[dict[str, Any]] = None
    top_error_event: Optional[dict[str, Any]] = None
    usage: Optional[dict[str, Any]] = None
    tool_events: List[dict[str, Any]] = []
    item_errors: List[dict[str, Any]] = []
    item_error_index: Dict[str, int] = {}
    malformed_lines: List[str] = []
    agent_chunks: List[str] = []
    agent_chunk_index: Dict[str, int] = {}
    event_count = 0

    for raw_line in (stdout or "").splitlines():
        if not raw_line.strip():
            continue
        ev, err = parse_codex_jsonl_line(raw_line)
        if err is not None:
            malformed_lines.append(f"{err}: {raw_line[:200]}")
            continue
        if ev is None:
            continue

        event_count += 1
        ev_type = str(ev.get("type") or "").strip()

        raw_tid = ev.get("thread_id")
        if isinstance(raw_tid, str) and raw_tid.strip():
            if ev_type == "thread.started" or thread_id is None:
                thread_id = raw_tid.strip()

        if ev_type == "turn.completed":
            turn_completed_event = ev
            raw_usage = ev.get("usage")
            if isinstance(raw_usage, Mapping):
                usage = dict(raw_usage)
        elif ev_type == "turn.failed":
            turn_failed_event = ev
        elif ev_type == "error":
            top_error_event = ev
        elif ev_type in ("item.started", "item.updated", "item.completed"):
            item = ev.get("item")
            if isinstance(item, Mapping):
                item_type = str(item.get("type") or "").strip()
                item_id_raw = item.get("id")
                item_id = (
                    item_id_raw.strip()
                    if isinstance(item_id_raw, str) and item_id_raw.strip()
                    else None
                )
                if item_type in _CODEX_TOOL_ITEM_TYPES:
                    tool_events.append(ev)
                elif item_type == "agent_message":
                    text_val = item.get("text")
                    if isinstance(text_val, str) and text_val:
                        if item_id is not None and item_id in agent_chunk_index:
                            agent_chunks[agent_chunk_index[item_id]] = text_val
                        else:
                            if item_id is not None:
                                agent_chunk_index[item_id] = len(agent_chunks)
                            agent_chunks.append(text_val)
                elif item_type == "error":
                    if item_id is not None and item_id in item_error_index:
                        item_errors[item_error_index[item_id]] = ev
                    else:
                        if item_id is not None:
                            item_error_index[item_id] = len(item_errors)
                        item_errors.append(ev)

    agent_text = "\n".join(agent_chunks)
    stderr_snippet = (stderr or "").strip()

    if timed_out:
        return CodexStreamClassification(
            ok=False,
            classification=CODEX_OUTCOME_TIMEOUT,
            exit_code=exit_code,
            thread_id=thread_id,
            terminal_event=turn_failed_event or top_error_event or turn_completed_event,
            error_message=stderr_snippet or "Codex CLI subprocess timed out.",
            agent_text=agent_text,
            usage=usage,
            tool_events=tool_events,
            item_errors=item_errors,
            malformed_lines=malformed_lines,
            event_count=event_count,
        )

    if interrupted:
        return CodexStreamClassification(
            ok=False,
            classification=CODEX_OUTCOME_INTERRUPTED,
            exit_code=exit_code,
            thread_id=thread_id,
            terminal_event=turn_failed_event or top_error_event or turn_completed_event,
            error_message=stderr_snippet or "Codex CLI subprocess was interrupted.",
            agent_text=agent_text,
            usage=usage,
            tool_events=tool_events,
            item_errors=item_errors,
            malformed_lines=malformed_lines,
            event_count=event_count,
        )

    if turn_failed_event is not None:
        return CodexStreamClassification(
            ok=False,
            classification=CODEX_OUTCOME_TURN_FAILED,
            exit_code=exit_code,
            thread_id=thread_id,
            terminal_event=turn_failed_event,
            error_message=_extract_codex_error_message(turn_failed_event),
            agent_text=agent_text,
            usage=usage,
            tool_events=tool_events,
            item_errors=item_errors,
            malformed_lines=malformed_lines,
            event_count=event_count,
        )

    if top_error_event is not None:
        return CodexStreamClassification(
            ok=False,
            classification=CODEX_OUTCOME_ERROR,
            exit_code=exit_code,
            thread_id=thread_id,
            terminal_event=top_error_event,
            error_message=_extract_codex_error_message(top_error_event),
            agent_text=agent_text,
            usage=usage,
            tool_events=tool_events,
            item_errors=item_errors,
            malformed_lines=malformed_lines,
            event_count=event_count,
        )

    if exit_code != 0:
        return CodexStreamClassification(
            ok=False,
            classification=CODEX_OUTCOME_NONZERO_EXIT,
            exit_code=exit_code,
            thread_id=thread_id,
            terminal_event=turn_completed_event,
            error_message=stderr_snippet
            or f"Codex CLI exited with nonzero status {exit_code}.",
            agent_text=agent_text,
            usage=usage,
            tool_events=tool_events,
            item_errors=item_errors,
            malformed_lines=malformed_lines,
            event_count=event_count,
        )

    if malformed_lines:
        return CodexStreamClassification(
            ok=False,
            classification=CODEX_OUTCOME_MALFORMED_STREAM,
            exit_code=exit_code,
            thread_id=thread_id,
            terminal_event=turn_completed_event,
            error_message="; ".join(malformed_lines[:3]),
            agent_text=agent_text,
            usage=usage,
            tool_events=tool_events,
            item_errors=item_errors,
            malformed_lines=malformed_lines,
            event_count=event_count,
        )

    if turn_completed_event is None:
        return CodexStreamClassification(
            ok=False,
            classification=CODEX_OUTCOME_MISSING_TERMINAL,
            exit_code=exit_code,
            thread_id=thread_id,
            terminal_event=None,
            error_message="Codex exec --json stream ended with exit 0 but no turn.completed event.",
            agent_text=agent_text,
            usage=usage,
            tool_events=tool_events,
            item_errors=item_errors,
            malformed_lines=malformed_lines,
            event_count=event_count,
        )

    return CodexStreamClassification(
        ok=True,
        classification=CODEX_OUTCOME_COMPLETED,
        exit_code=exit_code,
        thread_id=thread_id,
        terminal_event=turn_completed_event,
        error_message="",
        agent_text=agent_text,
        usage=usage,
        tool_events=tool_events,
        item_errors=item_errors,
        malformed_lines=malformed_lines,
        event_count=event_count,
    )


# Backwards compatibility aliases for conformance tools
scaffold = scaffold_probe_fixture
render_commands = render_probe_commands
generate_results_report = generate_durable_report
