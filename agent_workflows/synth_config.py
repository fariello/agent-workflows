"""User-local synth preferences, project policy, profile resolution, and capabilities.

Implements specification ``37jip-mej96`` configuration, roster, capability, isolation-preview,
and release-1 refusal rules (``R-10``, ``R-12`` to ``R-19a``, ``R-45``, ``R-73``, ``R-80``,
``R-99``, ``R-121``).

Pure stdlib except for existing ``agent_workflows`` seams:
- ``config.config_dir`` for user-local ``synth-preferences.json`` (never read from repo);
- ``project_context.project_config_dir`` for tracked ``project.json`` ``synth`` policy;
- ``runner_profiles.load`` and ``runner_profiles.resolve`` (read-only; never mutates
  ``runner-profiles.json`` or its ``roles`` map);
- ``research_contract.normalize_model`` and ``artifact_naming.ACES`` for model tokens;
- ``oc_models.discover_models`` / ``oc_models.strip_ansi`` for read-only catalog checks;
- ``host_sandbox_profile.detect_host_capabilities`` and ``check_action_capabilities`` for
  ``read_only`` host capability verdicts.
"""

from __future__ import annotations

import copy
import json
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType
from typing import (
    Any,
    Callable,
    Dict,
    Iterable,
    List,
    Mapping,
    Optional,
    Sequence,
    Tuple,
)

from agent_workflows import artifact_naming as _artifact_naming
from agent_workflows import config as _config
from agent_workflows import host_sandbox_profile as _host_sandbox
from agent_workflows import oc_models as _oc_models
from agent_workflows import project_context as _project_context
from agent_workflows import research_contract as _research_contract
from agent_workflows import runner_profiles as _runner_profiles

# ==================================================================================================
# Constants & closed vocabularies
# ==================================================================================================

SCHEMA_VERSION = 1
SUPPORTED_SCHEMA_VERSIONS: frozenset[int] = frozenset((1,))
PREFS_FILENAME = "synth-preferences.json"

ALLOWED_TOP_KEYS: frozenset[str] = frozenset(
    ("schema_version", "defaults", "rosters", "modes")
)
ALLOWED_DEFAULTS_KEYS: frozenset[str] = frozenset(
    ("roster", "mode", "gates", "commit", "concurrency", "allow_reduced")
)
ALLOWED_ROSTER_KEYS: frozenset[str] = frozenset(("participants", "roles"))
ALLOWED_PARTICIPANT_KEYS: frozenset[str] = frozenset(
    ("label", "profile", "model", "budget")
)
ALLOWED_BUDGET_KEYS: frozenset[str] = frozenset(
    ("task_size", "max_input_tokens", "max_output_tokens", "reserve_fraction")
)
ALLOWED_MODE_KEYS: frozenset[str] = frozenset(
    ("refine_cap", "synth_refine_cap", "max_dispatches", "retry_budget", "review")
)

ALLOWED_MODES: Tuple[str, ...] = ("quick", "thorough")
ALLOWED_GATES: Tuple[str, ...] = ("exceptions", "each")
ALLOWED_REVIEW_MODES: Tuple[str, ...] = ("self", "cross")
ALLOWED_SELECTION_MODES: Tuple[str, ...] = ("auto", "human")
ALLOWED_TASK_SIZES: Tuple[str, ...] = ("small", "normal", "large")
STAGE_ROLES: Tuple[str, ...] = (
    "synthesize",
    "select",
    "verify",
    "refine",
    "synth-refine",
)

SUPPORTED_RUNNERS: frozenset[str] = frozenset(("oc", "agy"))
RUNNER_TO_HOST: Mapping[str, str] = MappingProxyType(
    {"oc": "opencode", "agy": "antigravity"}
)
RUNNER_TO_ACE: Mapping[str, str] = MappingProxyType({"oc": "opencode", "agy": "agy"})

MIN_PARTICIPANTS = 1
MAX_PARTICIPANTS = 12

PARTICIPANT_LABEL_RE = re.compile(r"^[a-z][a-z0-9]{0,11}$")
ROSTER_NAME_RE = re.compile(r"^[a-z][a-z0-9-]{0,31}$")
AGY_EFFORT_SUFFIX_RE = re.compile(r"-(low|medium|high|xhigh|max)$")
PROVIDER_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")

ALLOWED_PROJECT_POLICY_KEYS: frozenset[str] = frozenset(
    (
        "max_participants",
        "max_dispatches_ceiling",
        "allowed_providers",
        "template_dir",
        "roster_templates",
    )
)
FORBIDDEN_POLICY_TEMPLATE_KEYS: frozenset[str] = frozenset(
    _runner_profiles.FORBIDDEN_PROFILE_KEYS
) | frozenset(("model_id", "runner", "variant", "agent", "effort"))

ALLOWED_FROZEN_CONFIG_KEYS: frozenset[str] = frozenset(
    (
        "schema_version",
        "kind",
        "mode",
        "gates",
        "commit",
        "concurrency",
        "allow_reduced",
        "refine_cap",
        "synth_refine_cap",
        "max_dispatches",
        "retry_budget",
        "review",
        "participants",
        "roles",
        "allow_uncataloged",
        "roster_name",
        "synthesizers",
        "selection_mode",
    )
)

BUILTIN_MODE_PROFILES: Mapping[str, Mapping[str, Any]] = MappingProxyType(
    {
        "thorough": MappingProxyType(
            {
                "refine_cap": 3,
                "synth_refine_cap": 3,
                "max_dispatches": 40,
                "retry_budget": 2,
                "review": "cross",
                "verify": True,
            }
        ),
        "quick": MappingProxyType(
            {
                "refine_cap": 0,
                "synth_refine_cap": 1,
                "max_dispatches": 12,
                "retry_budget": 2,
                "review": "self",
                "verify": False,
            }
        ),
    }
)

REFINE_CAP_BOUNDS = (0, 10)
SYNTH_REFINE_CAP_BOUNDS = (0, 10)
MAX_DISPATCHES_BOUNDS = (1, 200)
RETRY_BUDGET_BOUNDS = (0, 10)
CONCURRENCY_BOUNDS = (1, 8)
RESERVE_FRACTION_BOUNDS = (0.1, 0.9)

PROPOSED_SOL_MODEL = "openai/gpt-6.1-sol"
PROPOSED_SOL_VARIANT = "medium"
PROPOSED_SOL_MODEL_LABEL = "gpt61solmedium"
PROPOSED_SOL_PROFILE = "sol-med"
GEMINI38FLASH_MODEL_PREFIX = "gemini38flash"
GEMINI38FLASH_DEFAULT_BUDGET: Mapping[str, Any] = MappingProxyType(
    {"task_size": "small", "max_input_tokens": 60000}
)

WRITE_CONFINEMENT_LABEL = "detected (tracked paths and inputs only)"
NETWORK_ISOLATION_LABEL = "not-controlled"
WORKTREE_ISOLATION_LABEL = "enforced"

AGY_CATALOG_TIMEOUT = 10.0


# ==================================================================================================
# Typed refusal error
# ==================================================================================================


class SynthConfigError(Exception):
    """Fail-closed refusal for synth configuration, policy, profile, or capability errors."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        exit_code: int = 2,
        detail: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.exit_code = exit_code
        self.detail: Dict[str, Any] = dict(detail) if detail else {}

    def __str__(self) -> str:
        return f"[{self.code}] {self.message}"


# ==================================================================================================
# Data records
# ==================================================================================================


@dataclass(frozen=True)
class ParticipantSpec:
    """One roster entry binding a label to a runner profile, model token, and optional budget."""

    label: str
    profile: str
    model: str
    budget: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "budget", MappingProxyType(dict(self.budget)))

    def to_document(self) -> Dict[str, Any]:
        out: Dict[str, Any] = {
            "label": self.label,
            "profile": self.profile,
            "model": self.model,
        }
        if self.budget:
            out["budget"] = dict(self.budget)
        return out


@dataclass(frozen=True)
class RosterSpec:
    """One named roster: ordered participants and optional stage-role bindings."""

    participants: Tuple[ParticipantSpec, ...]
    roles: Mapping[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "roles", MappingProxyType(dict(self.roles)))

    def to_document(self) -> Dict[str, Any]:
        out: Dict[str, Any] = {
            "participants": [p.to_document() for p in self.participants]
        }
        if self.roles:
            out["roles"] = {k: self.roles[k] for k in sorted(self.roles)}
        return out


@dataclass(frozen=True)
class SynthPreferences:
    """Schema-1 user-local synth preferences stored at <config_dir>/synth-preferences.json."""

    schema_version: int = SCHEMA_VERSION
    defaults: Mapping[str, Any] = field(default_factory=dict)
    rosters: Mapping[str, RosterSpec] = field(default_factory=dict)
    modes: Mapping[str, Mapping[str, Any]] = field(default_factory=dict)
    source: Optional[Path] = None
    present: bool = False

    def __post_init__(self) -> None:
        object.__setattr__(self, "defaults", MappingProxyType(dict(self.defaults)))
        object.__setattr__(self, "rosters", MappingProxyType(dict(self.rosters)))
        frozen_modes = {k: MappingProxyType(dict(v)) for k, v in self.modes.items()}
        object.__setattr__(self, "modes", MappingProxyType(frozen_modes))

    def to_document(self) -> Dict[str, Any]:
        doc: Dict[str, Any] = {"schema_version": self.schema_version}
        if self.defaults:
            doc["defaults"] = dict(self.defaults)
        if self.rosters:
            doc["rosters"] = {
                name: self.rosters[name].to_document() for name in sorted(self.rosters)
            }
        if self.modes:
            doc["modes"] = {mode: dict(self.modes[mode]) for mode in sorted(self.modes)}
        return doc


@dataclass(frozen=True)
class ProjectSynthPolicy:
    """Tracked project policy parsed from <project_config_dir>/project.json under 'synth'."""

    max_participants: Optional[int] = None
    max_dispatches_ceiling: Optional[int] = None
    allowed_providers: Optional[Tuple[str, ...]] = None
    template_dir: Optional[str] = None
    roster_templates: Mapping[str, RosterSpec] = field(default_factory=dict)
    source: Optional[Path] = None
    present: bool = False

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "roster_templates", MappingProxyType(dict(self.roster_templates))
        )

    def to_dict(self) -> Dict[str, Any]:
        out: Dict[str, Any] = {}
        if self.max_participants is not None:
            out["max_participants"] = self.max_participants
        if self.max_dispatches_ceiling is not None:
            out["max_dispatches_ceiling"] = self.max_dispatches_ceiling
        if self.allowed_providers is not None:
            out["allowed_providers"] = list(self.allowed_providers)
        if self.template_dir is not None:
            out["template_dir"] = self.template_dir
        if self.roster_templates:
            out["roster_templates"] = {
                k: v.to_document() for k, v in sorted(self.roster_templates.items())
            }
        return out


@dataclass(frozen=True)
class ParticipantCapability:
    """Per-participant capability, catalog, and R-80 isolation preview row."""

    label: str
    runner: str
    ace: str
    profile: str
    model_id: str
    model_token: str
    variant: Optional[str]
    provider: str
    verdict: (
        str  # confirmable | ok | requested-unconfirmable | catalog-missing | refused
    )
    effort_verdict: Optional[str]
    catalog_present: Optional[bool]
    uncataloged_allowed: bool
    read_only_satisfied: bool
    worktree_isolation: str
    out_of_worktree_access: str
    isolation: str
    write_confinement: str
    network: str
    requested_model_effort: Optional[str] = None
    requested_variant: Optional[str] = None
    warnings: Tuple[str, ...] = ()
    detail: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "label": self.label,
            "runner": self.runner,
            "ace": self.ace,
            "profile": self.profile,
            "model_id": self.model_id,
            "model_token": self.model_token,
            "variant": self.variant,
            "provider": self.provider,
            "verdict": self.verdict,
            "effort_verdict": self.effort_verdict,
            "catalog_present": self.catalog_present,
            "uncataloged_allowed": self.uncataloged_allowed,
            "read_only_satisfied": self.read_only_satisfied,
            "worktree_isolation": self.worktree_isolation,
            "out_of_worktree_access": self.out_of_worktree_access,
            "isolation": self.isolation,
            "write_confinement": self.write_confinement,
            "network": self.network,
            "requested_model_effort": self.requested_model_effort,
            "requested_variant": self.requested_variant,
            "warnings": list(self.warnings),
            "detail": self.detail,
        }


@dataclass(frozen=True)
class ResolvedParticipant:
    """A resolved participant combining roster spec, ResolvedLaunch, and capability row."""

    label: str
    profile: str
    model_token: str
    launch: _runner_profiles.ResolvedLaunch
    capability: ParticipantCapability
    budget_overrides: Mapping[str, Any] = field(default_factory=dict)
    budget_source: str = "roster"

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "budget_overrides", MappingProxyType(dict(self.budget_overrides))
        )

    @property
    def runner(self) -> str:
        return self.launch.runner

    @property
    def ace(self) -> str:
        return RUNNER_TO_ACE.get(self.launch.runner, self.launch.runner)

    @property
    def model_id(self) -> str:
        return self.launch.model or ""

    @property
    def provider(self) -> str:
        return self.capability.provider

    def to_dict(self) -> Dict[str, Any]:
        return {
            "label": self.label,
            "profile": self.profile,
            "model": self.model_token,
            "runner": self.launch.runner,
            "ace": self.ace,
            "model_id": self.launch.model,
            "variant": self.launch.variant,
            "agent": self.launch.agent,
            "launch_provenance": dict(self.launch.provenance),
            "capability": self.capability.to_dict(),
            "budget": dict(self.budget_overrides),
            "budget_source": self.budget_source,
        }


@dataclass(frozen=True)
class ResolvedStageRoles:
    """Resolved stage-role assignments for a synth run."""

    synthesize: Optional[str]
    synth_refine: str
    verify: Optional[str]
    refine_reviewers: Mapping[str, str]
    explicit_refine_role: Optional[str] = None
    sources: Mapping[str, str] = field(default_factory=dict)
    select: Optional[str] = None

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "refine_reviewers", MappingProxyType(dict(self.refine_reviewers))
        )
        object.__setattr__(self, "sources", MappingProxyType(dict(self.sources)))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "synthesize": self.synthesize,
            "select": self.select,
            "synth-refine": self.synth_refine,
            "verify": self.verify,
            "refine_reviewers": dict(self.refine_reviewers),
            "explicit_refine_role": self.explicit_refine_role,
            "sources": dict(self.sources),
        }


@dataclass(frozen=True)
class ResolvedSynthConfig:
    """Complete resolved synth configuration with value-source provenance and capabilities."""

    kind: str  # "spec" | "research"
    mode: str  # "quick" | "thorough"
    gates: str  # "exceptions" | "each"
    commit: bool
    concurrency: int
    allow_reduced: bool
    refine_cap: int
    synth_refine_cap: int
    max_dispatches: int
    retry_budget: int
    review: str  # "self" | "cross"
    verify: bool
    participants: Tuple[ResolvedParticipant, ...]
    roles: ResolvedStageRoles
    value_sources: Mapping[str, str]
    distinct_model_count: int
    model_diversity: str
    providers: Tuple[str, ...]
    allow_uncataloged: Tuple[str, ...]
    policy: ProjectSynthPolicy
    roster_name: Optional[str] = None
    from_frozen_config: bool = False
    has_hidden_incumbent: bool = False
    warnings: Tuple[str, ...] = ()
    synthesizers: Tuple[str, ...] = ()
    selection_mode: str = "auto"

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "value_sources", MappingProxyType(dict(self.value_sources))
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "kind": self.kind,
            "mode": self.mode,
            "gates": self.gates,
            "commit": self.commit,
            "concurrency": self.concurrency,
            "allow_reduced": self.allow_reduced,
            "refine_cap": self.refine_cap,
            "synth_refine_cap": self.synth_refine_cap,
            "max_dispatches": self.max_dispatches,
            "retry_budget": self.retry_budget,
            "review": self.review,
            "verify": self.verify,
            "roster_name": self.roster_name,
            "from_frozen_config": self.from_frozen_config,
            "has_hidden_incumbent": self.has_hidden_incumbent,
            "distinct_model_count": self.distinct_model_count,
            "model_diversity": self.model_diversity,
            "providers": list(self.providers),
            "allow_uncataloged": list(self.allow_uncataloged),
            "synthesizers": list(self.synthesizers),
            "selection_mode": self.selection_mode,
            "participants": [p.to_dict() for p in self.participants],
            "roles": self.roles.to_dict(),
            "value_sources": dict(self.value_sources),
            "warnings": list(self.warnings),
        }


@dataclass(frozen=True)
class ProfileProposal:
    """Explicit non-mutating profile proposal returned by config_init."""

    profile_name: str
    runner: str
    model: str
    variant: Optional[str]
    model_token: str
    note: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "profile_name": self.profile_name,
            "runner": self.runner,
            "model": self.model,
            "variant": self.variant,
            "model_token": self.model_token,
            "note": self.note,
        }


@dataclass(frozen=True)
class ConfigActionResult:
    """Result of a preview-by-default config operation."""

    applied: bool
    path: Path
    preferences: SynthPreferences
    changed: bool = True
    message: str = ""
    proposals: Tuple[ProfileProposal, ...] = ()
    capabilities: Tuple[ParticipantCapability, ...] = ()
    warnings: Tuple[str, ...] = ()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "applied": self.applied,
            "path": str(self.path),
            "changed": self.changed,
            "message": self.message,
            "preferences": self.preferences.to_document(),
            "proposals": [p.to_dict() for p in self.proposals],
            "capabilities": [c.to_dict() for c in self.capabilities],
            "warnings": list(self.warnings),
        }


# ==================================================================================================
# Validation helpers
# ==================================================================================================


def _check_keys(
    context: str,
    mapping: Mapping[str, Any],
    allowed: frozenset[str],
    *,
    forbidden: frozenset[str] = _runner_profiles.FORBIDDEN_PROFILE_KEYS,
    error_code: str = "invalid-config",
) -> None:
    """Reject forbidden and unknown keys fail-closed."""
    for key in sorted(mapping.keys()):
        if not isinstance(key, str):
            raise SynthConfigError(
                error_code, f"{context}: keys must be strings, got {type(key).__name__}"
            )
        low = key.lower()
        if low in forbidden:
            raise SynthConfigError(
                error_code,
                f"{context}: key {key!r} is forbidden (credentials, inline launch overrides, "
                "and execution commands are not permitted in synth configuration)",
            )
        if key not in allowed:
            raise SynthConfigError(
                error_code,
                f"{context}: unknown key {key!r} (allowed: {sorted(allowed)})",
            )


def _check_int_range(
    field_name: str,
    value: Any,
    bounds: Tuple[int, int],
    *,
    error_code: str = "invalid-config",
) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise SynthConfigError(
            error_code,
            f"{field_name} must be an integer, got {type(value).__name__}",
        )
    lo, hi = bounds
    if value < lo or value > hi:
        raise SynthConfigError(
            error_code,
            f"{field_name} must be between {lo} and {hi}, got {value}",
        )
    return value


def _check_positive_int(
    field_name: str,
    value: Any,
    *,
    error_code: str = "invalid-config",
) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise SynthConfigError(
            error_code,
            f"{field_name} must be a positive integer, got {value!r}",
        )
    return value


def _check_bool(
    field_name: str,
    value: Any,
    *,
    error_code: str = "invalid-config",
) -> bool:
    if not isinstance(value, bool):
        raise SynthConfigError(
            error_code,
            f"{field_name} must be a boolean, got {type(value).__name__}",
        )
    return value


def _check_float_range(
    field_name: str,
    value: Any,
    bounds: Tuple[float, float],
    *,
    error_code: str = "invalid-config",
) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise SynthConfigError(
            error_code,
            f"{field_name} must be a number, got {type(value).__name__}",
        )
    fval = float(value)
    lo, hi = bounds
    if fval < lo or fval > hi:
        raise SynthConfigError(
            error_code,
            f"{field_name} must be between {lo:g} and {hi:g}, got {fval:g}",
        )
    return fval


def validate_participant_label(label: Any) -> str:
    if not isinstance(label, str) or not PARTICIPANT_LABEL_RE.match(label):
        raise SynthConfigError(
            "invalid-config",
            f"participant label {label!r} must match [a-z][a-z0-9]{{0,11}}",
        )
    return label


def validate_roster_name(name: Any) -> str:
    if not isinstance(name, str) or not ROSTER_NAME_RE.match(name):
        raise SynthConfigError(
            "invalid-config",
            f"roster name {name!r} must match [a-z][a-z0-9-]{{0,31}}",
        )
    return name


def validate_model_token(
    token: Any,
    *,
    repo_root: Optional[Path] = None,
) -> str:
    """Validate a participant model token via research_contract.normalize_model.

    Requires BOTH res.ok and res.recognized, and refuses 'reconciliation' and any
    ACE token in artifact_naming.ACES (37jip-mej96 R-73, R-90, AC-42).
    """
    if not isinstance(token, str) or not token.strip():
        raise SynthConfigError(
            "token-unknown",
            "participant model token is missing; specify :<token> from the model vocabulary "
            "(add one with 'aw research add-model <token> --apply')",
        )
    raw = token.strip()
    if "/" in raw:
        raise SynthConfigError(
            "token-unknown",
            f"model token {token!r} looks like a provider model id, not a vocabulary token; "
            f"register a token with 'aw research add-model <token> --apply'",
        )
    res = _research_contract.normalize_model(raw, repo_root=repo_root)
    if not res.ok or not res.recognized or res.value is None:
        candidate = res.value or raw.lower()
        sugg = f" (did you mean {res.suggestion!r}?)" if res.suggestion else ""
        raise SynthConfigError(
            "token-unknown",
            f"unrecognized model token {token!r}{sugg}; add it with "
            f"'aw research add-model {candidate} --apply'",
        )
    if res.value == "reconciliation":
        raise SynthConfigError(
            "token-unknown",
            "model token 'reconciliation' is reserved for multi-contributor synthesis records "
            "and cannot be assigned to a participant; add a model token with "
            "'aw research add-model <token> --apply'",
        )
    if res.value in _artifact_naming.ACES:
        raise SynthConfigError(
            "token-unknown",
            f"model token {res.value!r} is an ACE name ({list(_artifact_naming.ACES)}), not a "
            "model token; add a model token with 'aw research add-model <token> --apply'",
        )
    return res.value


def validate_budget_dict(
    raw: Any,
    *,
    context: str = "budget",
    error_code: str = "invalid-config",
) -> Dict[str, Any]:
    """Validate an optional per-participant budget mapping (R-50)."""
    if raw is None:
        return {}
    if not isinstance(raw, Mapping):
        raise SynthConfigError(error_code, f"{context} must be an object")
    _check_keys(context, raw, ALLOWED_BUDGET_KEYS, error_code=error_code)
    out: Dict[str, Any] = {}
    if "task_size" in raw and raw["task_size"] is not None:
        val = raw["task_size"]
        if not isinstance(val, str) or val not in ALLOWED_TASK_SIZES:
            raise SynthConfigError(
                error_code,
                f"{context}.task_size must be one of {list(ALLOWED_TASK_SIZES)}, got {val!r}",
            )
        out["task_size"] = val
    if "max_input_tokens" in raw and raw["max_input_tokens"] is not None:
        out["max_input_tokens"] = _check_positive_int(
            f"{context}.max_input_tokens",
            raw["max_input_tokens"],
            error_code=error_code,
        )
    if "max_output_tokens" in raw and raw["max_output_tokens"] is not None:
        out["max_output_tokens"] = _check_positive_int(
            f"{context}.max_output_tokens",
            raw["max_output_tokens"],
            error_code=error_code,
        )
    if "reserve_fraction" in raw and raw["reserve_fraction"] is not None:
        out["reserve_fraction"] = _check_float_range(
            f"{context}.reserve_fraction",
            raw["reserve_fraction"],
            RESERVE_FRACTION_BOUNDS,
            error_code=error_code,
        )
    return out


def validate_stage_role_name(role: Any) -> str:
    """Validate a synth stage role name, explicitly refusing 'generate' (R-14, AC-60)."""
    if not isinstance(role, str) or not role.strip():
        raise SynthConfigError(
            "invalid-role",
            f"stage role must be one of {list(STAGE_ROLES)}, got {role!r}",
        )
    clean = role.strip()
    if clean == "generate":
        raise SynthConfigError(
            "invalid-role",
            "stage role 'generate' cannot be assigned via --role or roster roles; "
            "use --only to select generating participants",
        )
    if clean not in STAGE_ROLES:
        raise SynthConfigError(
            "invalid-role",
            f"unknown stage role {clean!r}; expected one of {list(STAGE_ROLES)}",
        )
    return clean


def _parse_roster_spec(
    name: str,
    raw: Any,
    *,
    repo_root: Optional[Path] = None,
    policy_template: bool = False,
    error_code: str = "invalid-config",
) -> RosterSpec:
    context = f"roster {name!r}"
    if not isinstance(raw, Mapping):
        raise SynthConfigError(error_code, f"{context} must be an object")
    forbidden = (
        FORBIDDEN_POLICY_TEMPLATE_KEYS
        if policy_template
        else _runner_profiles.FORBIDDEN_PROFILE_KEYS
    )
    _check_keys(
        context, raw, ALLOWED_ROSTER_KEYS, forbidden=forbidden, error_code=error_code
    )
    raw_participants = raw.get("participants")
    if not isinstance(raw_participants, list):
        raise SynthConfigError(
            error_code, f"{context}.participants must be a non-empty list"
        )
    if not (MIN_PARTICIPANTS <= len(raw_participants) <= MAX_PARTICIPANTS):
        raise SynthConfigError(
            error_code,
            f"{context}.participants must contain between {MIN_PARTICIPANTS} and "
            f"{MAX_PARTICIPANTS} participants, got {len(raw_participants)}",
        )

    participants: List[ParticipantSpec] = []
    seen_labels: set[str] = set()
    for idx, entry in enumerate(raw_participants):
        p_ctx = f"{context}.participants[{idx}]"
        if not isinstance(entry, Mapping):
            raise SynthConfigError(error_code, f"{p_ctx} must be an object")
        _check_keys(
            p_ctx,
            entry,
            ALLOWED_PARTICIPANT_KEYS,
            forbidden=forbidden,
            error_code=error_code,
        )
        label = validate_participant_label(entry.get("label"))
        if label in seen_labels:
            raise SynthConfigError(
                error_code, f"{context}: duplicate participant label {label!r}"
            )
        seen_labels.add(label)

        profile_name = entry.get("profile")
        if not isinstance(profile_name, str) or not profile_name.strip():
            raise SynthConfigError(
                error_code, f"{p_ctx}.profile must be a non-empty runner profile name"
            )
        if policy_template and "/" in profile_name:
            raise SynthConfigError(
                error_code,
                f"{p_ctx}.profile ({profile_name!r}) must name a runner profile, "
                "never an inline provider/model id",
            )
        try:
            profile_name = _runner_profiles.validate_profile_name(profile_name)
        except _runner_profiles.RunnerProfileError as exc:
            raise SynthConfigError(error_code, f"{p_ctx}.profile: {exc}") from exc

        raw_model = entry.get("model")
        if policy_template and isinstance(raw_model, str) and "/" in raw_model:
            raise SynthConfigError(
                error_code,
                f"{p_ctx}.model ({raw_model!r}) must be a vocabulary token, "
                "never an inline provider/model id",
            )
        model_token = validate_model_token(raw_model, repo_root=repo_root)
        budget = validate_budget_dict(
            entry.get("budget"), context=f"{p_ctx}.budget", error_code=error_code
        )
        participants.append(
            ParticipantSpec(
                label=label, profile=profile_name, model=model_token, budget=budget
            )
        )

    roles: Dict[str, str] = {}
    raw_roles = raw.get("roles")
    if raw_roles is not None:
        if not isinstance(raw_roles, Mapping):
            raise SynthConfigError(error_code, f"{context}.roles must be an object")
        for r_key, r_val in raw_roles.items():
            if isinstance(r_key, str) and r_key.lower() in forbidden:
                raise SynthConfigError(
                    error_code, f"{context}.roles: key {r_key!r} is forbidden"
                )
            stage_role = validate_stage_role_name(r_key)
            target_label = validate_participant_label(r_val)
            if target_label not in seen_labels:
                raise SynthConfigError(
                    error_code,
                    f"{context}.roles.{stage_role} references unknown participant "
                    f"label {target_label!r} (roster labels: {sorted(seen_labels)})",
                )
            roles[stage_role] = target_label

    return RosterSpec(participants=tuple(participants), roles=roles)


def _parse_mode_overrides(
    mode_name: str,
    raw: Any,
    *,
    error_code: str = "invalid-config",
) -> Dict[str, Any]:
    context = f"modes.{mode_name}"
    if mode_name not in ALLOWED_MODES:
        raise SynthConfigError(
            error_code,
            f"unknown mode {mode_name!r} (allowed: {list(ALLOWED_MODES)})",
        )
    if not isinstance(raw, Mapping):
        raise SynthConfigError(error_code, f"{context} must be an object")
    _check_keys(context, raw, ALLOWED_MODE_KEYS, error_code=error_code)
    out: Dict[str, Any] = {}
    if "refine_cap" in raw and raw["refine_cap"] is not None:
        out["refine_cap"] = _check_int_range(
            f"{context}.refine_cap",
            raw["refine_cap"],
            REFINE_CAP_BOUNDS,
            error_code=error_code,
        )
    if "synth_refine_cap" in raw and raw["synth_refine_cap"] is not None:
        out["synth_refine_cap"] = _check_int_range(
            f"{context}.synth_refine_cap",
            raw["synth_refine_cap"],
            SYNTH_REFINE_CAP_BOUNDS,
            error_code=error_code,
        )
    if "max_dispatches" in raw and raw["max_dispatches"] is not None:
        out["max_dispatches"] = _check_int_range(
            f"{context}.max_dispatches",
            raw["max_dispatches"],
            MAX_DISPATCHES_BOUNDS,
            error_code=error_code,
        )
    if "retry_budget" in raw and raw["retry_budget"] is not None:
        out["retry_budget"] = _check_int_range(
            f"{context}.retry_budget",
            raw["retry_budget"],
            RETRY_BUDGET_BOUNDS,
            error_code=error_code,
        )
    if "review" in raw and raw["review"] is not None:
        val = raw["review"]
        if not isinstance(val, str) or val not in ALLOWED_REVIEW_MODES:
            raise SynthConfigError(
                error_code,
                f"{context}.review must be one of {list(ALLOWED_REVIEW_MODES)}, got {val!r}",
            )
        out["review"] = val
    return out


def _parse_defaults(
    raw: Any,
    known_rosters: Iterable[str],
    *,
    error_code: str = "invalid-config",
) -> Dict[str, Any]:
    if raw is None:
        return {}
    if not isinstance(raw, Mapping):
        raise SynthConfigError(error_code, "'defaults' must be an object")
    _check_keys("defaults", raw, ALLOWED_DEFAULTS_KEYS, error_code=error_code)
    roster_set = set(known_rosters)
    out: Dict[str, Any] = {}
    if "roster" in raw and raw["roster"] is not None:
        r_name = validate_roster_name(raw["roster"])
        if r_name not in roster_set:
            raise SynthConfigError(
                error_code,
                f"defaults.roster references unknown roster {r_name!r} "
                f"(known rosters: {sorted(roster_set)})",
            )
        out["roster"] = r_name
    if "mode" in raw and raw["mode"] is not None:
        val = raw["mode"]
        if not isinstance(val, str) or val not in ALLOWED_MODES:
            raise SynthConfigError(
                error_code,
                f"defaults.mode must be one of {list(ALLOWED_MODES)}, got {val!r}",
            )
        out["mode"] = val
    if "gates" in raw and raw["gates"] is not None:
        val = raw["gates"]
        if not isinstance(val, str) or val not in ALLOWED_GATES:
            raise SynthConfigError(
                error_code,
                f"defaults.gates must be one of {list(ALLOWED_GATES)}, got {val!r}",
            )
        out["gates"] = val
    if "commit" in raw and raw["commit"] is not None:
        out["commit"] = _check_bool(
            "defaults.commit", raw["commit"], error_code=error_code
        )
    if "concurrency" in raw and raw["concurrency"] is not None:
        out["concurrency"] = _check_int_range(
            "defaults.concurrency",
            raw["concurrency"],
            CONCURRENCY_BOUNDS,
            error_code=error_code,
        )
    if "allow_reduced" in raw and raw["allow_reduced"] is not None:
        out["allow_reduced"] = _check_bool(
            "defaults.allow_reduced", raw["allow_reduced"], error_code=error_code
        )
    return out


# ==================================================================================================
# User-local preferences storage (R-17, R-19)
# ==================================================================================================


def preferences_path(config_dir_override: Optional[Path] = None) -> Path:
    """Return <config_dir>/synth-preferences.json (never inside the repository)."""
    base = (
        Path(config_dir_override)
        if config_dir_override is not None
        else _config.config_dir()
    )
    return base / PREFS_FILENAME


def empty_preferences(
    source: Optional[Path] = None,
    present: bool = False,
) -> SynthPreferences:
    """Return a valid empty schema-1 SynthPreferences instance."""
    return SynthPreferences(
        schema_version=SCHEMA_VERSION,
        defaults={},
        rosters={},
        modes={},
        source=source,
        present=present,
    )


def from_document(
    raw: Any,
    *,
    source: Optional[Path] = None,
    present: bool = True,
    repo_root: Optional[Path] = None,
) -> SynthPreferences:
    """Validate and construct SynthPreferences from a decoded JSON object."""
    if not isinstance(raw, Mapping):
        raise SynthConfigError(
            "invalid-config", "synth preferences document must be a JSON object"
        )

    version = raw.get("schema_version")
    if isinstance(version, bool) or not isinstance(version, int):
        raise SynthConfigError(
            "schema-unsupported",
            f"synth preferences must declare integer schema_version == {SCHEMA_VERSION}, "
            f"got {version!r}",
        )
    if version not in SUPPORTED_SCHEMA_VERSIONS:
        raise SynthConfigError(
            "schema-unsupported",
            f"unsupported synth preferences schema_version {version} "
            f"(supported: {sorted(SUPPORTED_SCHEMA_VERSIONS)}); upgrade aw rather than "
            "overwriting the file",
        )

    _check_keys("synth-preferences", raw, ALLOWED_TOP_KEYS)

    rosters: Dict[str, RosterSpec] = {}
    raw_rosters = raw.get("rosters")
    if raw_rosters is not None:
        if not isinstance(raw_rosters, Mapping):
            raise SynthConfigError("invalid-config", "'rosters' must be an object")
        for r_name, r_body in raw_rosters.items():
            clean_name = validate_roster_name(r_name)
            rosters[clean_name] = _parse_roster_spec(
                clean_name, r_body, repo_root=repo_root
            )

    defaults = _parse_defaults(raw.get("defaults"), rosters.keys())

    modes: Dict[str, Dict[str, Any]] = {}
    raw_modes = raw.get("modes")
    if raw_modes is not None:
        if not isinstance(raw_modes, Mapping):
            raise SynthConfigError("invalid-config", "'modes' must be an object")
        for m_name, m_body in raw_modes.items():
            if not isinstance(m_name, str):
                raise SynthConfigError("invalid-config", "mode names must be strings")
            modes[m_name] = _parse_mode_overrides(m_name, m_body)

    return SynthPreferences(
        schema_version=version,
        defaults=defaults,
        rosters=rosters,
        modes=modes,
        source=source,
        present=present,
    )


def dumps_preferences(prefs: SynthPreferences) -> str:
    """Serialize SynthPreferences canonically as indented UTF-8 JSON."""
    return json.dumps(prefs.to_document(), indent=2, sort_keys=True) + "\n"


def _on_disk_schema_version(target: Path) -> Optional[int]:
    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if isinstance(raw, Mapping):
        version = raw.get("schema_version")
        if isinstance(version, int) and not isinstance(version, bool):
            return version
    return None


def load_preferences(
    path: Optional[Path] = None,
    *,
    repo_root: Optional[Path] = None,
) -> SynthPreferences:
    """Load user-local synth preferences. Absent -> empty; malformed or newer -> exit 2."""
    target = Path(path) if path is not None else preferences_path()
    if not target.exists():
        return empty_preferences(source=target, present=False)
    try:
        text = target.read_text(encoding="utf-8")
    except OSError as exc:
        raise SynthConfigError(
            "invalid-config", f"cannot read synth preferences {target}: {exc}"
        ) from exc
    try:
        raw = json.loads(text)
    except ValueError as exc:
        raise SynthConfigError(
            "invalid-config", f"synth preferences {target} is not valid JSON: {exc}"
        ) from exc
    return from_document(raw, source=target, present=True, repo_root=repo_root)


def save_preferences(
    prefs: SynthPreferences,
    path: Optional[Path] = None,
    *,
    repo_root: Optional[Path] = None,
) -> Path:
    """Validate and atomically save synth preferences; never overwrite an unknown schema version."""
    target = Path(path) if path is not None else preferences_path()
    validated = from_document(
        prefs.to_document(), source=target, present=True, repo_root=repo_root
    )

    if target.is_file():
        existing_version = _on_disk_schema_version(target)
        if (
            existing_version is not None
            and existing_version not in SUPPORTED_SCHEMA_VERSIONS
        ):
            raise SynthConfigError(
                "schema-unsupported",
                f"refusing to overwrite {target}: on-disk schema_version is {existing_version}, "
                f"which this aw does not support (supported: {sorted(SUPPORTED_SCHEMA_VERSIONS)}). "
                "File left unchanged.",
            )

    payload = dumps_preferences(validated)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise SynthConfigError(
            "invalid-config", f"cannot create directory {target.parent}: {exc}"
        ) from exc

    try:
        fd, tmp_name = tempfile.mkstemp(
            dir=str(target.parent), prefix=".synth-preferences.", suffix=".tmp"
        )
    except OSError as exc:
        raise SynthConfigError(
            "invalid-config", f"cannot create temp file beside {target}: {exc}"
        ) from exc
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, str(target))
    except BaseException as exc:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        if isinstance(exc, OSError):
            raise SynthConfigError(
                "invalid-config", f"cannot write synth preferences {target}: {exc}"
            ) from exc
        raise
    return target


# ==================================================================================================
# Project policy loading & enforcement (R-17, R-18)
# ==================================================================================================


def derive_provider(runner: str, model_id: str) -> str:
    """Derive provider name: prefix before '/' for provider/model, or 'google' for single-segment agy."""
    if "/" in model_id:
        return model_id.split("/", 1)[0]
    if runner == "agy":
        return "google"
    return runner


def load_project_policy(
    repo_root: Path,
    *,
    aw_home: Optional[Path] = None,
) -> ProjectSynthPolicy:
    """Load and validate tracked project policy from <project_config_dir>/project.json['synth']."""
    repo_resolved = Path(repo_root).resolve()
    cfg_dir = _project_context.project_config_dir(repo_resolved, aw_home=aw_home)
    project_json = cfg_dir / "project.json"
    if not project_json.is_file():
        return ProjectSynthPolicy(source=project_json, present=False)

    try:
        raw_doc = json.loads(project_json.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise SynthConfigError(
            "invalid-policy",
            f"cannot parse project policy file {project_json}: {exc}",
        ) from exc

    if (
        not isinstance(raw_doc, Mapping)
        or "synth" not in raw_doc
        or raw_doc["synth"] is None
    ):
        return ProjectSynthPolicy(source=project_json, present=False)

    raw_synth = raw_doc["synth"]
    if not isinstance(raw_synth, Mapping):
        raise SynthConfigError(
            "invalid-policy", "project.json 'synth' policy must be a JSON object"
        )
    _check_keys(
        "project.json synth",
        raw_synth,
        ALLOWED_PROJECT_POLICY_KEYS,
        error_code="invalid-policy",
    )

    max_participants: Optional[int] = None
    if "max_participants" in raw_synth and raw_synth["max_participants"] is not None:
        max_participants = _check_int_range(
            "synth.max_participants",
            raw_synth["max_participants"],
            (MIN_PARTICIPANTS, MAX_PARTICIPANTS),
            error_code="invalid-policy",
        )

    max_dispatches_ceiling: Optional[int] = None
    if (
        "max_dispatches_ceiling" in raw_synth
        and raw_synth["max_dispatches_ceiling"] is not None
    ):
        max_dispatches_ceiling = _check_int_range(
            "synth.max_dispatches_ceiling",
            raw_synth["max_dispatches_ceiling"],
            MAX_DISPATCHES_BOUNDS,
            error_code="invalid-policy",
        )

    allowed_providers: Optional[Tuple[str, ...]] = None
    if "allowed_providers" in raw_synth and raw_synth["allowed_providers"] is not None:
        raw_provs = raw_synth["allowed_providers"]
        if not isinstance(raw_provs, list):
            raise SynthConfigError(
                "invalid-policy",
                "synth.allowed_providers must be a list of provider names",
            )
        provs: List[str] = []
        for item in raw_provs:
            if not isinstance(item, str) or not PROVIDER_NAME_RE.match(item):
                raise SynthConfigError(
                    "invalid-policy",
                    f"synth.allowed_providers contains invalid provider name {item!r}",
                )
            provs.append(item)
        allowed_providers = tuple(provs)

    template_dir: Optional[str] = None
    if "template_dir" in raw_synth and raw_synth["template_dir"] is not None:
        raw_td = raw_synth["template_dir"]
        if not isinstance(raw_td, str) or not raw_td.strip():
            raise SynthConfigError(
                "invalid-policy", "synth.template_dir must be a non-empty relative path"
            )
        td_clean = raw_td.strip()
        td_path = Path(td_clean)
        if td_path.is_absolute() or td_clean.startswith("~"):
            raise SynthConfigError(
                "invalid-policy",
                f"synth.template_dir {td_clean!r} must be relative to the repository root",
            )
        if ".." in td_path.parts:
            raise SynthConfigError(
                "invalid-policy",
                f"synth.template_dir {td_clean!r} must not contain parent-directory traversal ('..')",
            )
        resolved_td = (repo_resolved / td_path).resolve()
        try:
            resolved_td.relative_to(repo_resolved)
        except ValueError:
            raise SynthConfigError(
                "invalid-policy",
                f"synth.template_dir {td_clean!r} resolves outside the repository root",
            ) from None
        template_dir = td_clean

    roster_templates: Dict[str, RosterSpec] = {}
    if "roster_templates" in raw_synth and raw_synth["roster_templates"] is not None:
        raw_rt = raw_synth["roster_templates"]
        if not isinstance(raw_rt, Mapping):
            raise SynthConfigError(
                "invalid-policy", "synth.roster_templates must be an object"
            )
        for rt_name, rt_body in raw_rt.items():
            clean_name = validate_roster_name(rt_name)
            roster_templates[clean_name] = _parse_roster_spec(
                clean_name,
                rt_body,
                repo_root=repo_resolved,
                policy_template=True,
                error_code="invalid-policy",
            )

    return ProjectSynthPolicy(
        max_participants=max_participants,
        max_dispatches_ceiling=max_dispatches_ceiling,
        allowed_providers=allowed_providers,
        template_dir=template_dir,
        roster_templates=roster_templates,
        source=project_json,
        present=True,
    )


def enforce_project_policy(
    policy: ProjectSynthPolicy,
    *,
    participants: Sequence[ResolvedParticipant],
    max_dispatches: int,
) -> None:
    """Enforce project policy ceilings and allowed_providers post-resolution (R-18)."""
    if (
        policy.max_participants is not None
        and len(participants) > policy.max_participants
    ):
        raise SynthConfigError(
            "policy-ceiling",
            f"resolved participant count ({len(participants)}) exceeds project policy "
            f"synth.max_participants ({policy.max_participants})",
        )
    if (
        policy.max_dispatches_ceiling is not None
        and max_dispatches > policy.max_dispatches_ceiling
    ):
        raise SynthConfigError(
            "policy-ceiling",
            f"resolved max_dispatches ({max_dispatches}) exceeds project policy "
            f"synth.max_dispatches_ceiling ({policy.max_dispatches_ceiling})",
        )
    if policy.allowed_providers is not None:
        allowed = set(policy.allowed_providers)
        for p in participants:
            if p.provider not in allowed:
                raise SynthConfigError(
                    "provider-not-allowed",
                    f"participant {p.label!r} uses provider {p.provider!r}, which is not "
                    f"permitted by project policy synth.allowed_providers ({sorted(allowed)})",
                )


# ==================================================================================================
# Catalog discovery & host capability seams (R-10, R-12, R-13, R-16, R-80)
# ==================================================================================================


def parse_agy_models_output(text: str) -> Tuple[str, ...]:
    """Parse `agy models` stdout into deduplicated model ids after stripping ANSI."""
    cleaned = _oc_models.strip_ansi(text or "")
    seen: Dict[str, None] = {}
    for raw_line in cleaned.splitlines():
        line = raw_line.strip()
        if not line or "Fetching available models" in line:
            continue
        parts = line.split(None, 1)
        if not parts:
            continue
        model_id = parts[0].strip()
        if not re.match(r"^[A-Za-z0-9][-._A-Za-z0-9]+$", model_id):
            continue
        if model_id.lower() in ("model", "name", "id", "alias"):
            continue
        seen.setdefault(model_id, None)
    return tuple(seen)


def discover_agy_catalog(
    agy_binary: str = "agy",
    *,
    timeout: float = AGY_CATALOG_TIMEOUT,
    runner: Optional[Callable[..., Any]] = None,
    which_fn: Optional[Callable[[str], Optional[str]]] = None,
) -> Optional[Tuple[str, ...]]:
    """Probe `agy models` read-only (`shell=False`, never `--refresh`)."""
    run = subprocess.run if runner is None else runner
    which = shutil.which if which_fn is None else which_fn
    exe = agy_binary if runner is not None else (which(agy_binary) or agy_binary)
    argv = [str(exe), "models"]
    for tok in argv:
        if tok in _oc_models.FORBIDDEN_CATALOG_FLAGS:
            raise SynthConfigError(
                "invalid-config",
                f"refusing forbidden catalog flag {tok!r} in agy catalog probe",
            )
    try:
        proc = run(
            argv,
            capture_output=True,
            text=True,
            timeout=timeout,
            shell=False,
            check=False,
        )
    except (FileNotFoundError, OSError, subprocess.SubprocessError):
        return None
    if getattr(proc, "returncode", 1) != 0:
        return None
    models = parse_agy_models_output(getattr(proc, "stdout", "") or "")
    return models if models else None


def discover_runner_catalog(
    runner_name: str,
    *,
    oc_catalog_probe: Optional[Callable[[], Optional[Sequence[str]]]] = None,
    agy_catalog_probe: Optional[Callable[[], Optional[Sequence[str]]]] = None,
    subprocess_runner: Optional[Callable[..., Any]] = None,
) -> Optional[Tuple[str, ...]]:
    """Return discoverable model IDs for runner_name ('oc' or 'agy'), or None if unavailable."""
    if runner_name == "oc":
        if oc_catalog_probe is not None:
            res = oc_catalog_probe()
            return tuple(res) if res is not None else None
        catalog = _oc_models.discover_models(runner=subprocess_runner)
        return tuple(catalog.models) if catalog.available else None
    if runner_name == "agy":
        if agy_catalog_probe is not None:
            res = agy_catalog_probe()
            return tuple(res) if res is not None else None
        return discover_agy_catalog(runner=subprocess_runner)
    return None


def default_host_read_only_checker(
    runner_name: str,
) -> _host_sandbox.ActionCapabilityVerdict:
    """Check `read_only` action capability for a runner mapped onto host_sandbox_profile."""
    host = RUNNER_TO_HOST.get(runner_name, runner_name)
    caps = _host_sandbox.detect_host_capabilities(host)
    return _host_sandbox.check_action_capabilities(
        _host_sandbox.ACTION_READ_ONLY, caps, host=host
    )


def resolve_participant_launch(
    profile_cfg: _runner_profiles.ProfileConfig,
    profile_name: str,
) -> _runner_profiles.ResolvedLaunch:
    """Resolve one participant's profile exclusively via runner_profiles.resolve (R-10)."""
    try:
        launch = _runner_profiles.resolve(profile_cfg, profile=profile_name)
    except _runner_profiles.RunnerProfileError as exc:
        raise SynthConfigError(
            "profile-unresolved",
            f"runner profile {profile_name!r} could not be resolved: {exc}",
        ) from exc
    if not launch.model:
        raise SynthConfigError(
            "profile-unresolved",
            f"runner profile {profile_name!r} has no configured model; synth requires an "
            "explicit model id on every participant profile",
        )
    return launch


def assess_participant_capability(
    participant: ParticipantSpec,
    launch: _runner_profiles.ResolvedLaunch,
    *,
    catalog_models: Optional[Sequence[str]],
    allow_uncataloged: bool = False,
    host_capability_checker: Optional[
        Callable[[str], _host_sandbox.ActionCapabilityVerdict]
    ] = None,
) -> ParticipantCapability:
    """Build the capability and R-80 isolation row for one resolved participant."""
    runner_name = launch.runner
    ace = RUNNER_TO_ACE.get(runner_name, runner_name)
    model_id = launch.model or ""
    provider = derive_provider(runner_name, model_id)

    is_oc = runner_name == "oc"
    isolation = "enforced" if is_oc else "instruction-only"
    out_of_worktree = "denied" if is_oc else "not-controlled"

    warnings: List[str] = []
    effort_verdict: Optional[str] = None
    requested_model_effort: Optional[str] = None
    requested_variant: Optional[str] = launch.variant

    # Unsupported runner -> refused
    if runner_name not in SUPPORTED_RUNNERS:
        return ParticipantCapability(
            label=participant.label,
            runner=runner_name,
            ace=ace,
            profile=participant.profile,
            model_id=model_id,
            model_token=participant.model,
            variant=launch.variant,
            provider=provider,
            verdict="refused",
            effort_verdict=None,
            catalog_present=None,
            uncataloged_allowed=allow_uncataloged,
            read_only_satisfied=False,
            worktree_isolation=WORKTREE_ISOLATION_LABEL,
            out_of_worktree_access="not-controlled",
            isolation="instruction-only",
            write_confinement=WRITE_CONFINEMENT_LABEL,
            network=NETWORK_ISOLATION_LABEL,
            warnings=(),
            detail=(
                f"runner {runner_name!r} is deferred outside release 1; use "
                "--prepare-only with 'aw synth import --returns'"
            ),
        )

    checker = (
        host_capability_checker
        if host_capability_checker is not None
        else default_host_read_only_checker
    )
    ro_verdict = checker(runner_name)

    if runner_name == "agy":
        effort_verdict = "requested-unconfirmable"
        m_suffix = AGY_EFFORT_SUFFIX_RE.search(model_id.lower())
        if m_suffix is not None:
            requested_model_effort = m_suffix.group(1)
            if (
                launch.variant is not None
                and launch.variant.lower() != requested_model_effort
            ):
                warnings.append("effort-ambiguous")

    catalog_present: Optional[bool]
    if catalog_models is None:
        catalog_present = False
    else:
        catalog_present = model_id in set(catalog_models)

    detail = ""
    if not ro_verdict.satisfied:
        verdict = "refused"
        detail = (
            f"host read_only capability unsatisfied for {RUNNER_TO_HOST[runner_name]}: "
            f"missing {', '.join(ro_verdict.missing)}"
        )
    elif not catalog_present:
        warnings.append("catalog-missing")
        if allow_uncataloged:
            verdict = (
                "requested-unconfirmable" if runner_name == "agy" else "confirmable"
            )
            detail = (
                f"model {model_id!r} absent from {runner_name} catalog; "
                f"permitted via --allow-uncataloged {participant.label}"
            )
        else:
            verdict = "catalog-missing"
            detail = (
                f"model {model_id!r} is not in the discoverable {runner_name} catalog; "
                f"pass --allow-uncataloged {participant.label} to permit it"
            )
    elif runner_name == "agy":
        verdict = "requested-unconfirmable"
    else:
        verdict = "confirmable"

    return ParticipantCapability(
        label=participant.label,
        runner=runner_name,
        ace=ace,
        profile=participant.profile,
        model_id=model_id,
        model_token=participant.model,
        variant=launch.variant,
        provider=provider,
        verdict=verdict,
        effort_verdict=effort_verdict,
        catalog_present=catalog_present,
        uncataloged_allowed=allow_uncataloged,
        read_only_satisfied=ro_verdict.satisfied,
        worktree_isolation=WORKTREE_ISOLATION_LABEL,
        out_of_worktree_access=out_of_worktree,
        isolation=isolation,
        write_confinement=WRITE_CONFINEMENT_LABEL,
        network=NETWORK_ISOLATION_LABEL,
        requested_model_effort=requested_model_effort,
        requested_variant=requested_variant,
        warnings=tuple(warnings),
        detail=detail,
    )


# ==================================================================================================
# Parsing CLI participant / role specifications
# ==================================================================================================


def parse_participant_spec(
    raw: str,
    *,
    repo_root: Optional[Path] = None,
) -> ParticipantSpec:
    """Parse '<label>=<profile>:<token>' for --with or `config roster set --participant`.

    Refuses missing ':<token>' rather than deriving a token from a model ID (R-73, E-02.4).
    """
    if not isinstance(raw, str) or "=" not in raw:
        raise SynthConfigError(
            "invalid-config",
            f"participant specification {raw!r} must have form '<label>=<profile>:<token>'",
        )
    label_raw, rhs = raw.split("=", 1)
    label = validate_participant_label(label_raw.strip())
    if ":" not in rhs:
        raise SynthConfigError(
            "token-unknown",
            f"participant {label!r} ({raw!r}) is missing ':<token>'; aw synth does not "
            "derive a model token from a model id. Specify '<label>=<profile>:<token>' "
            "(register unknown tokens with 'aw research add-model <token> --apply').",
        )
    profile_raw, token_raw = rhs.split(":", 1)
    try:
        profile_name = _runner_profiles.validate_profile_name(profile_raw.strip())
    except _runner_profiles.RunnerProfileError as exc:
        raise SynthConfigError(
            "invalid-config", f"participant {label!r} profile: {exc}"
        ) from exc
    token = validate_model_token(token_raw.strip(), repo_root=repo_root)
    return ParticipantSpec(label=label, profile=profile_name, model=token)


def parse_role_overrides(
    raw_roles: Optional[Sequence[str] | Mapping[str, str]],
) -> Dict[str, str]:
    """Parse repeatable '--role <stage>=<label>' flags or a mapping."""
    if not raw_roles:
        return {}
    out: Dict[str, str] = {}
    if isinstance(raw_roles, Mapping):
        for k, v in raw_roles.items():
            stage = validate_stage_role_name(k)
            out[stage] = validate_participant_label(v)
        return out
    for item in raw_roles:
        if not isinstance(item, str) or "=" not in item:
            raise SynthConfigError(
                "invalid-role",
                f"--role value {item!r} must have form '<stage>=<label>'",
            )
        stage_raw, label_raw = item.split("=", 1)
        stage = validate_stage_role_name(stage_raw.strip())
        out[stage] = validate_participant_label(label_raw.strip())
    return out


def parse_only_labels(only: Optional[str | Sequence[str]]) -> Optional[List[str]]:
    """Parse '--only <label>[,<label>...]' into a list of unique labels."""
    if only is None:
        return None
    raw_items: List[str] = []
    if isinstance(only, str):
        raw_items.extend(part.strip() for part in only.split(","))
    else:
        for chunk in only:
            raw_items.extend(part.strip() for part in str(chunk).split(","))
    cleaned = [x for x in raw_items if x]
    if not cleaned:
        raise SynthConfigError(
            "invalid-config", "--only must specify at least one participant label"
        )
    deduped: List[str] = []
    for item in cleaned:
        lbl = validate_participant_label(item)
        if lbl not in deduped:
            deduped.append(lbl)
    return deduped


def parse_synthesizers(
    synthesizers: Optional[str | Sequence[str]],
) -> Tuple[str, ...]:
    """Parse '--synthesizers <label>,<label>[,...]' into an ordered tuple of unique labels.

    Returns () when synthesizers is None. Refuses empty non-None input, invalid participant
    labels, duplicates, or fewer than 2 labels with exit 2 'invalid-synthesizers'.
    """
    if synthesizers is None:
        return ()
    raw_items: List[str] = []
    if isinstance(synthesizers, str):
        if not synthesizers.strip():
            raise SynthConfigError(
                "invalid-synthesizers",
                "--synthesizers must specify at least 2 distinct participant labels",
            )
        for part in synthesizers.split(","):
            tok = part.strip()
            if not tok:
                raise SynthConfigError(
                    "invalid-synthesizers",
                    f"--synthesizers {synthesizers!r} contains an empty participant label",
                )
            raw_items.append(tok)
    elif isinstance(synthesizers, Sequence) and not isinstance(
        synthesizers, (bytes, bytearray)
    ):
        for chunk in synthesizers:
            if not isinstance(chunk, str) or not chunk.strip():
                raise SynthConfigError(
                    "invalid-synthesizers",
                    f"--synthesizers contains invalid participant entry {chunk!r}",
                )
            for part in chunk.split(","):
                tok = part.strip()
                if not tok:
                    raise SynthConfigError(
                        "invalid-synthesizers",
                        f"--synthesizers contains an empty participant label in {chunk!r}",
                    )
                raw_items.append(tok)
    else:
        raise SynthConfigError(
            "invalid-synthesizers",
            f"--synthesizers must be a comma-separated string or list of labels, "
            f"got {type(synthesizers).__name__}",
        )

    if not raw_items:
        raise SynthConfigError(
            "invalid-synthesizers",
            "--synthesizers must specify at least 2 distinct participant labels",
        )

    labels: List[str] = []
    seen: set[str] = set()
    for item in raw_items:
        if not PARTICIPANT_LABEL_RE.match(item):
            raise SynthConfigError(
                "invalid-synthesizers",
                f"--synthesizers contains invalid participant label {item!r} "
                "(must match [a-z][a-z0-9]{0,11})",
            )
        if item in seen:
            raise SynthConfigError(
                "invalid-synthesizers",
                f"--synthesizers contains duplicate participant label {item!r}",
            )
        seen.add(item)
        labels.append(item)

    if len(labels) < 2:
        raise SynthConfigError(
            "invalid-synthesizers",
            f"--synthesizers requires at least 2 distinct participant labels "
            f"(got {len(labels)}: {labels}); for a single synthesizer, use "
            f"'--role synthesize={labels[0]}' (or '--role synthesize=<label>') instead",
        )
    return tuple(labels)


# ==================================================================================================
# Stage role resolution (Section 5.3)
# ==================================================================================================


def resolve_stage_roles(
    participants: Sequence[ParticipantSpec],
    *,
    mode: str,
    review_mode: str,
    roster_roles: Mapping[str, str],
    roster_role_source: str,
    explicit_roles: Mapping[str, str],
    review_flag_explicit: bool = False,
    has_hidden_incumbent: bool = False,
    synthesizers: Sequence[str] = (),
    selection_mode: str = "auto",
    gates: str = "exceptions",
) -> ResolvedStageRoles:
    """Resolve synthesize, select, synth-refine, verify, and refine roles per 37jip-mej96 Section 5.3."""
    labels = [p.label for p in participants]
    label_set = set(labels)
    n = len(labels)
    syn_tuple = tuple(synthesizers)
    syn_set = set(syn_tuple)
    multi_synth = len(syn_tuple) >= 2

    # Explicit --role flags MUST name labels present in the active (post---only) subset.
    for role_name, target in explicit_roles.items():
        validate_stage_role_name(role_name)
        if target not in label_set:
            raise SynthConfigError(
                "invalid-role",
                f"--role {role_name}={target} names a participant not in the active roster "
                f"({labels})",
            )

    sources: Dict[str, str] = {}
    sources_count = n + (1 if has_hidden_incumbent else 0)

    # synthesize
    synthesize: Optional[str] = None
    if multi_synth:
        sources["roles.synthesize"] = "builtin"
    elif sources_count >= 2:
        if "synthesize" in explicit_roles:
            synthesize = explicit_roles["synthesize"]
            sources["roles.synthesize"] = "flag"
        elif roster_roles.get("synthesize") in label_set:
            synthesize = roster_roles["synthesize"]
            sources["roles.synthesize"] = roster_role_source
        else:
            synthesize = labels[0]
            sources["roles.synthesize"] = "builtin"
    else:
        sources["roles.synthesize"] = "builtin"

    # select (multi-synthesizer mode only)
    select_role: Optional[str] = None
    if multi_synth:
        if selection_mode == "human" or gates == "each":
            select_role = None
            sources["roles.select"] = "builtin"
        elif "select" in explicit_roles:
            select_role = explicit_roles["select"]
            sources["roles.select"] = "flag"
        elif roster_roles.get("select") in label_set:
            select_role = roster_roles["select"]
            sources["roles.select"] = roster_role_source
        else:
            select_role = next((lbl for lbl in labels if lbl not in syn_set), None)
            sources["roles.select"] = "builtin"
    else:
        sources["roles.select"] = "builtin"

    # synth-refine
    if "synth-refine" in explicit_roles:
        synth_refine = explicit_roles["synth-refine"]
        sources["roles.synth-refine"] = "flag"
    elif roster_roles.get("synth-refine") in label_set:
        synth_refine = roster_roles["synth-refine"]
        sources["roles.synth-refine"] = roster_role_source
    else:
        if multi_synth:
            other = next((lbl for lbl in labels if lbl not in syn_set), labels[0])
            synth_refine = other
        elif synthesize is not None and n >= 2:
            other = next((lbl for lbl in labels if lbl != synthesize), labels[0])
            synth_refine = other
        else:
            synth_refine = labels[0]
        sources["roles.synth-refine"] = "builtin"

    # verify (thorough mode only)
    verify_role: Optional[str] = None
    if mode == "thorough":
        if "verify" in explicit_roles:
            verify_role = explicit_roles["verify"]
            sources["roles.verify"] = "flag"
        elif roster_roles.get("verify") in label_set:
            verify_role = roster_roles["verify"]
            sources["roles.verify"] = roster_role_source
        else:
            verify_role = synth_refine
            sources["roles.verify"] = "builtin"
    else:
        sources["roles.verify"] = "builtin"

    # refine (per-candidate reviewer map when N >= 2)
    refine_reviewers: Dict[str, str] = {}
    explicit_refine: Optional[str] = None
    if n >= 2:
        if "refine" in explicit_roles:
            explicit_refine = explicit_roles["refine"]
            for lbl in labels:
                refine_reviewers[lbl] = explicit_refine
            sources["roles.refine"] = "flag"
        elif review_flag_explicit:
            if review_mode == "self":
                for lbl in labels:
                    refine_reviewers[lbl] = lbl
            else:
                for idx, lbl in enumerate(labels):
                    refine_reviewers[lbl] = labels[(idx + 1) % n]
            sources["roles.refine"] = "flag"
        elif roster_roles.get("refine") in label_set:
            explicit_refine = roster_roles["refine"]
            for lbl in labels:
                refine_reviewers[lbl] = explicit_refine
            sources["roles.refine"] = roster_role_source
        elif review_mode == "self":
            for lbl in labels:
                refine_reviewers[lbl] = lbl
            sources["roles.refine"] = "builtin"
        else:
            for idx, lbl in enumerate(labels):
                refine_reviewers[lbl] = labels[(idx + 1) % n]
            sources["roles.refine"] = "builtin"
    else:
        sources["roles.refine"] = "builtin"

    return ResolvedStageRoles(
        synthesize=synthesize,
        synth_refine=synth_refine,
        verify=verify_role,
        refine_reviewers=refine_reviewers,
        explicit_refine_role=explicit_refine,
        sources=sources,
        select=select_role,
    )


# ==================================================================================================
# Frozen config export and import (R-19a)
# ==================================================================================================


def export_frozen_config(
    resolved: ResolvedSynthConfig,
    *,
    resolved_budgets: Optional[Mapping[str, Mapping[str, Any]]] = None,
) -> Dict[str, Any]:
    """Export a resolved configuration as JSON-serializable dict accepted by --config (R-19a)."""
    participants_out: List[Dict[str, Any]] = []
    for p in resolved.participants:
        entry: Dict[str, Any] = {
            "label": p.label,
            "profile": p.profile,
            "model": p.model_token,
        }
        budget_map: Dict[str, Any] = {}
        if resolved_budgets and p.label in resolved_budgets:
            budget_map = {
                k: v
                for k, v in resolved_budgets[p.label].items()
                if k in ALLOWED_BUDGET_KEYS and v is not None
            }
        elif p.budget_overrides:
            budget_map = dict(p.budget_overrides)
        if budget_map:
            entry["budget"] = budget_map
        participants_out.append(entry)

    roles_out: Dict[str, str] = {}
    if resolved.roles.synthesize is not None:
        roles_out["synthesize"] = resolved.roles.synthesize
    if resolved.synthesizers and resolved.roles.select is not None:
        roles_out["select"] = resolved.roles.select
    roles_out["synth-refine"] = resolved.roles.synth_refine
    if resolved.roles.verify is not None:
        roles_out["verify"] = resolved.roles.verify
    if resolved.roles.explicit_refine_role is not None:
        roles_out["refine"] = resolved.roles.explicit_refine_role

    doc: Dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "kind": resolved.kind,
        "mode": resolved.mode,
        "gates": resolved.gates,
        "commit": resolved.commit,
        "concurrency": resolved.concurrency,
        "allow_reduced": resolved.allow_reduced,
        "refine_cap": resolved.refine_cap,
        "synth_refine_cap": resolved.synth_refine_cap,
        "max_dispatches": resolved.max_dispatches,
        "retry_budget": resolved.retry_budget,
        "review": resolved.review,
        "participants": participants_out,
        "roles": roles_out,
        "allow_uncataloged": list(resolved.allow_uncataloged),
    }
    if resolved.synthesizers:
        doc["synthesizers"] = list(resolved.synthesizers)
        doc["selection_mode"] = resolved.selection_mode
    if resolved.roster_name is not None:
        doc["roster_name"] = resolved.roster_name
    return doc


def load_frozen_config(
    path: Path,
    *,
    repo_root: Optional[Path] = None,
) -> Dict[str, Any]:
    """Load and validate a frozen config file for `--config <file>` (R-19a)."""
    target = Path(path)
    if not target.is_file():
        raise SynthConfigError(
            "invalid-config", f"frozen config file not found: {target}"
        )
    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise SynthConfigError(
            "invalid-config", f"cannot parse frozen config {target}: {exc}"
        ) from exc
    if not isinstance(raw, Mapping):
        raise SynthConfigError("invalid-config", "frozen config must be a JSON object")

    version = raw.get("schema_version")
    if isinstance(version, bool) or not isinstance(version, int):
        raise SynthConfigError(
            "schema-unsupported",
            f"frozen config must declare integer schema_version == {SCHEMA_VERSION}, got {version!r}",
        )
    if version not in SUPPORTED_SCHEMA_VERSIONS:
        raise SynthConfigError(
            "schema-unsupported",
            f"unsupported frozen config schema_version {version}",
        )

    _check_keys("frozen-config", raw, ALLOWED_FROZEN_CONFIG_KEYS)

    # Validate roster structure inside frozen config
    roster = _parse_roster_spec(
        "config",
        {
            "participants": raw.get("participants"),
            **({"roles": raw["roles"]} if raw.get("roles") is not None else {}),
        },
        repo_root=repo_root,
    )

    out: Dict[str, Any] = {
        "schema_version": version,
        "roster": roster,
    }
    if "kind" in raw and raw["kind"] is not None:
        if raw["kind"] not in ("spec", "research"):
            raise SynthConfigError(
                "invalid-config",
                f"frozen config kind must be 'spec' or 'research', got {raw['kind']!r}",
            )
        out["kind"] = raw["kind"]
    if "mode" in raw and raw["mode"] is not None:
        if raw["mode"] not in ALLOWED_MODES:
            raise SynthConfigError(
                "invalid-config",
                f"frozen config mode must be one of {list(ALLOWED_MODES)}, got {raw['mode']!r}",
            )
        out["mode"] = raw["mode"]
    if "gates" in raw and raw["gates"] is not None:
        if raw["gates"] not in ALLOWED_GATES:
            raise SynthConfigError(
                "invalid-config",
                f"frozen config gates must be one of {list(ALLOWED_GATES)}, got {raw['gates']!r}",
            )
        out["gates"] = raw["gates"]
    if "commit" in raw and raw["commit"] is not None:
        out["commit"] = _check_bool("frozen config commit", raw["commit"])
    if "concurrency" in raw and raw["concurrency"] is not None:
        out["concurrency"] = _check_int_range(
            "frozen config concurrency", raw["concurrency"], CONCURRENCY_BOUNDS
        )
    if "allow_reduced" in raw and raw["allow_reduced"] is not None:
        out["allow_reduced"] = _check_bool(
            "frozen config allow_reduced", raw["allow_reduced"]
        )
    if "refine_cap" in raw and raw["refine_cap"] is not None:
        out["refine_cap"] = _check_int_range(
            "frozen config refine_cap", raw["refine_cap"], REFINE_CAP_BOUNDS
        )
    if "synth_refine_cap" in raw and raw["synth_refine_cap"] is not None:
        out["synth_refine_cap"] = _check_int_range(
            "frozen config synth_refine_cap",
            raw["synth_refine_cap"],
            SYNTH_REFINE_CAP_BOUNDS,
        )
    if "max_dispatches" in raw and raw["max_dispatches"] is not None:
        out["max_dispatches"] = _check_int_range(
            "frozen config max_dispatches", raw["max_dispatches"], MAX_DISPATCHES_BOUNDS
        )
    if "retry_budget" in raw and raw["retry_budget"] is not None:
        out["retry_budget"] = _check_int_range(
            "frozen config retry_budget", raw["retry_budget"], RETRY_BUDGET_BOUNDS
        )
    if "review" in raw and raw["review"] is not None:
        if raw["review"] not in ALLOWED_REVIEW_MODES:
            raise SynthConfigError(
                "invalid-config",
                f"frozen config review must be one of {list(ALLOWED_REVIEW_MODES)}, got {raw['review']!r}",
            )
        out["review"] = raw["review"]
    if "allow_uncataloged" in raw and raw["allow_uncataloged"] is not None:
        raw_au = raw["allow_uncataloged"]
        if not isinstance(raw_au, list):
            raise SynthConfigError(
                "invalid-config", "frozen config allow_uncataloged must be a list"
            )
        out["allow_uncataloged"] = tuple(validate_participant_label(x) for x in raw_au)
    if "roster_name" in raw and raw["roster_name"] is not None:
        out["roster_name"] = validate_roster_name(raw["roster_name"])
    if "synthesizers" in raw and raw["synthesizers"] is not None:
        raw_syn = raw["synthesizers"]
        if not isinstance(raw_syn, list):
            raise SynthConfigError(
                "invalid-synthesizers",
                "frozen config synthesizers must be a list of participant labels",
            )
        parsed_syn = parse_synthesizers(raw_syn)
        if "synthesize" in roster.roles:
            raise SynthConfigError(
                "conflicting-synthesizer-flags",
                "frozen config cannot set both 'synthesizers' and 'roles.synthesize'",
            )
        if len(roster.participants) >= 2:
            roster_labels = {p.label for p in roster.participants}
            unknown_syn = [lbl for lbl in parsed_syn if lbl not in roster_labels]
            if unknown_syn:
                raise SynthConfigError(
                    "invalid-synthesizers",
                    f"frozen config synthesizers names unknown participant(s) {unknown_syn} "
                    f"(participants: {[p.label for p in roster.participants]})",
                )
        out["synthesizers"] = parsed_syn
    if "selection_mode" in raw and raw["selection_mode"] is not None:
        val_sm = raw["selection_mode"]
        if not isinstance(val_sm, str) or val_sm not in ALLOWED_SELECTION_MODES:
            raise SynthConfigError(
                "invalid-selection-mode",
                f"frozen config selection_mode must be one of {list(ALLOWED_SELECTION_MODES)}, "
                f"got {val_sm!r}",
            )
        out["selection_mode"] = val_sm
    return out


# ==================================================================================================
# Complete Precedence Resolution (E-01 & E-02)
# ==================================================================================================


def resolve_synth_config(
    *,
    repo_root: Path,
    kind: str = "spec",
    mode: Optional[str] = None,
    roster: Optional[str] = None,
    with_participants: Optional[Sequence[str]] = None,
    only: Optional[str | Sequence[str]] = None,
    roles: Optional[Sequence[str] | Mapping[str, str]] = None,
    gates: Optional[str] = None,
    commit: Optional[bool] = None,
    concurrency: Optional[int] = None,
    allow_reduced: Optional[bool] = None,
    refine_cap: Optional[int] = None,
    synth_refine_cap: Optional[int] = None,
    max_dispatches: Optional[int] = None,
    retry_budget: Optional[int] = None,
    review: Optional[str] = None,
    allow_uncataloged: Optional[Sequence[str]] = None,
    synthesizers: Optional[str | Sequence[str]] = None,
    selection_mode: Optional[str] = None,
    config_file: Optional[Path] = None,
    has_hidden_incumbent: bool = False,
    apply: bool = False,
    prefs_path: Optional[Path] = None,
    profiles_path: Optional[Path] = None,
    profile_config: Optional[_runner_profiles.ProfileConfig] = None,
    aw_home: Optional[Path] = None,
    oc_catalog_probe: Optional[Callable[[], Optional[Sequence[str]]]] = None,
    agy_catalog_probe: Optional[Callable[[], Optional[Sequence[str]]]] = None,
    host_capability_checker: Optional[
        Callable[[str], _host_sandbox.ActionCapabilityVerdict]
    ] = None,
    subprocess_runner: Optional[Callable[..., Any]] = None,
) -> ResolvedSynthConfig:
    """Resolve synth configuration across all layers, profiles, capabilities, and policy ceilings."""
    if kind not in ("spec", "research"):
        raise SynthConfigError(
            "invalid-config", f"kind must be 'spec' or 'research', got {kind!r}"
        )

    # Validate explicit CLI flag shapes early
    if roster is not None and with_participants:
        raise SynthConfigError(
            "invalid-config",
            "cannot specify both --roster and --with; pass one or the other",
        )
    if config_file is not None and roster is not None:
        raise SynthConfigError(
            "invalid-config",
            "cannot specify both --config and --roster; --config does not read synth-preferences.json",
        )

    if mode is not None and mode not in ALLOWED_MODES:
        raise SynthConfigError(
            "invalid-config",
            f"--mode must be one of {list(ALLOWED_MODES)}, got {mode!r}",
        )
    if gates is not None and gates not in ALLOWED_GATES:
        raise SynthConfigError(
            "invalid-config",
            f"--gates must be one of {list(ALLOWED_GATES)}, got {gates!r}",
        )
    if review is not None and review not in ALLOWED_REVIEW_MODES:
        raise SynthConfigError(
            "invalid-config",
            f"--review must be one of {list(ALLOWED_REVIEW_MODES)}, got {review!r}",
        )
    if selection_mode is not None and (
        not isinstance(selection_mode, str)
        or selection_mode not in ALLOWED_SELECTION_MODES
    ):
        raise SynthConfigError(
            "invalid-selection-mode",
            f"--selection-mode must be one of {list(ALLOWED_SELECTION_MODES)}, "
            f"got {selection_mode!r}",
        )
    if commit is not None:
        _check_bool("--commit", commit)
    if allow_reduced is not None:
        _check_bool("--allow-reduced", allow_reduced)
    if concurrency is not None:
        _check_int_range("--concurrency", concurrency, CONCURRENCY_BOUNDS)
    if refine_cap is not None:
        _check_int_range("--refine-cap", refine_cap, REFINE_CAP_BOUNDS)
    if synth_refine_cap is not None:
        _check_int_range(
            "--synth-refine-cap", synth_refine_cap, SYNTH_REFINE_CAP_BOUNDS
        )
    if max_dispatches is not None:
        _check_int_range("--max-dispatches", max_dispatches, MAX_DISPATCHES_BOUNDS)
    if retry_budget is not None:
        _check_int_range("--retry-budget", retry_budget, RETRY_BUDGET_BOUNDS)

    # Multi-synthesizer step (a): syntax, count >= 2, uniqueness
    flag_synthesizers = parse_synthesizers(synthesizers)
    explicit_roles = parse_role_overrides(roles)
    only_labels = parse_only_labels(only)

    # Load tracked project policy (always enforced, even with --config)
    repo_resolved = Path(repo_root).resolve()
    policy = load_project_policy(repo_resolved, aw_home=aw_home)

    value_sources: Dict[str, str] = {}
    frozen: Optional[Dict[str, Any]] = None
    prefs: Optional[SynthPreferences] = None

    if config_file is not None:
        # R-19a: --config NEVER reads synth-preferences.json.
        frozen = load_frozen_config(Path(config_file), repo_root=repo_resolved)
    else:
        prefs = load_preferences(prefs_path, repo_root=repo_resolved)

    # Resolve roster (whole replacement across levels; never merged)
    roster_name: Optional[str] = None
    roster_spec: RosterSpec
    roster_source: str
    budget_base_source: str

    if with_participants:
        parsed_parts = tuple(
            parse_participant_spec(item, repo_root=repo_resolved)
            for item in with_participants
        )
        if not (MIN_PARTICIPANTS <= len(parsed_parts) <= MAX_PARTICIPANTS):
            raise SynthConfigError(
                "invalid-config",
                f"--with must provide between {MIN_PARTICIPANTS} and {MAX_PARTICIPANTS} "
                f"participants, got {len(parsed_parts)}",
            )
        seen: set[str] = set()
        for p in parsed_parts:
            if p.label in seen:
                raise SynthConfigError(
                    "invalid-config",
                    f"duplicate participant label {p.label!r} in --with",
                )
            seen.add(p.label)
        roster_spec = RosterSpec(participants=parsed_parts, roles={})
        roster_source = "flag"
        budget_base_source = "flag"
    elif frozen is not None:
        roster_spec = frozen["roster"]
        roster_name = frozen.get("roster_name")
        roster_source = "config"
        budget_base_source = "config"
    else:
        assert prefs is not None
        chosen_roster = roster if roster is not None else prefs.defaults.get("roster")
        if chosen_roster is None:
            raise SynthConfigError(
                "no-roster-configured",
                "no synth roster is configured (missing synth-preferences.json or defaults.roster). "
                "Create one with 'aw synth config init --apply' or pass participants explicitly with '--with'.",
            )
        clean_rname = validate_roster_name(chosen_roster)
        if clean_rname in prefs.rosters:
            roster_spec = prefs.rosters[clean_rname]
            roster_name = clean_rname
            roster_source = f"roster:{clean_rname}"
            budget_base_source = "roster"
        elif clean_rname in policy.roster_templates:
            roster_spec = policy.roster_templates[clean_rname]
            roster_name = clean_rname
            roster_source = "project"
            budget_base_source = "project"
        else:
            raise SynthConfigError(
                "no-roster-configured"
                if not prefs.present and roster is None
                else "roster-not-found",
                f"unknown synth roster {clean_rname!r}; run 'aw synth config init --apply' or pass '--with'",
            )

    value_sources["roster"] = roster_source

    # Apply --only subset filter
    active_participants: Tuple[ParticipantSpec, ...] = roster_spec.participants
    if only_labels is not None:
        by_label = {p.label: p for p in roster_spec.participants}
        unknown_only = [lbl for lbl in only_labels if lbl not in by_label]
        if unknown_only:
            raise SynthConfigError(
                "invalid-config",
                f"--only names unknown participant label(s) {unknown_only} "
                f"(roster labels: {list(by_label.keys())})",
            )
        active_participants = tuple(by_label[lbl] for lbl in only_labels)
        value_sources["only"] = "flag"

    n_participants = len(active_participants)

    # Helper for scalar precedence resolution
    def pick_setting(
        key: str,
        flag_val: Any,
        *,
        frozen_key: Optional[str] = None,
        default_key: Optional[str] = None,
        mode_key: Optional[str] = None,
        mode_name: Optional[str] = None,
        builtin_val: Any,
    ) -> Any:
        if flag_val is not None:
            value_sources[key] = "flag"
            return flag_val
        if frozen is not None and frozen_key is not None and frozen_key in frozen:
            value_sources[key] = "config"
            return frozen[frozen_key]
        if (
            prefs is not None
            and default_key is not None
            and default_key in prefs.defaults
        ):
            value_sources[key] = "user-defaults"
            return prefs.defaults[default_key]
        if (
            prefs is not None
            and mode_key is not None
            and mode_name is not None
            and mode_name in prefs.modes
            and mode_key in prefs.modes[mode_name]
        ):
            value_sources[key] = f"modes.{mode_name}"
            return prefs.modes[mode_name][mode_key]
        value_sources[key] = "builtin"
        return builtin_val

    resolved_mode: str = pick_setting(
        "mode",
        mode,
        frozen_key="mode",
        default_key="mode",
        builtin_val="thorough",
    )
    mode_defaults = BUILTIN_MODE_PROFILES[resolved_mode]

    resolved_gates: str = pick_setting(
        "gates",
        gates,
        frozen_key="gates",
        default_key="gates",
        builtin_val="exceptions",
    )
    resolved_commit: bool = pick_setting(
        "commit",
        commit,
        frozen_key="commit",
        default_key="commit",
        builtin_val=False,
    )
    resolved_allow_reduced: bool = pick_setting(
        "allow_reduced",
        allow_reduced,
        frozen_key="allow_reduced",
        default_key="allow_reduced",
        builtin_val=False,
    )
    resolved_concurrency: int = pick_setting(
        "concurrency",
        concurrency,
        frozen_key="concurrency",
        default_key="concurrency",
        builtin_val=min(n_participants, 3),
    )

    resolved_refine_cap: int = pick_setting(
        "refine_cap",
        refine_cap,
        frozen_key="refine_cap",
        mode_key="refine_cap",
        mode_name=resolved_mode,
        builtin_val=int(mode_defaults["refine_cap"]),
    )
    resolved_synth_refine_cap: int = pick_setting(
        "synth_refine_cap",
        synth_refine_cap,
        frozen_key="synth_refine_cap",
        mode_key="synth_refine_cap",
        mode_name=resolved_mode,
        builtin_val=int(mode_defaults["synth_refine_cap"]),
    )
    resolved_max_dispatches: int = pick_setting(
        "max_dispatches",
        max_dispatches,
        frozen_key="max_dispatches",
        mode_key="max_dispatches",
        mode_name=resolved_mode,
        builtin_val=int(mode_defaults["max_dispatches"]),
    )
    resolved_retry_budget: int = pick_setting(
        "retry_budget",
        retry_budget,
        frozen_key="retry_budget",
        mode_key="retry_budget",
        mode_name=resolved_mode,
        builtin_val=int(mode_defaults["retry_budget"]),
    )
    builtin_review = (
        "cross" if (resolved_mode == "thorough" and n_participants >= 2) else "self"
    )
    resolved_review: str = pick_setting(
        "review",
        review,
        frozen_key="review",
        mode_key="review",
        mode_name=resolved_mode,
        builtin_val=builtin_review,
    )
    resolved_verify = bool(mode_defaults["verify"])

    # Resolve multi-synthesizer settings (flag > config > builtin)
    if flag_synthesizers:
        resolved_synthesizers: Tuple[str, ...] = flag_synthesizers
        value_sources["synthesizers"] = "flag"
    elif frozen is not None and frozen.get("synthesizers"):
        resolved_synthesizers = tuple(frozen["synthesizers"])
        value_sources["synthesizers"] = "config"
    else:
        resolved_synthesizers = ()
        value_sources["synthesizers"] = "builtin"

    resolved_selection_mode: str = pick_setting(
        "selection_mode",
        selection_mode,
        frozen_key="selection_mode",
        builtin_val="auto",
    )

    # Multi-synthesizer validation in strict fail-closed order (b) -> (c) -> (d) -> (e):
    # (b) active synthesizers vs explicit --role synthesize=<label>
    if resolved_synthesizers and "synthesize" in explicit_roles:
        raise SynthConfigError(
            "conflicting-synthesizer-flags",
            "cannot combine --synthesizers with explicit '--role synthesize=<label>'; "
            "use either --synthesizers for multiple alternative syntheses or "
            "'--role synthesize=<label>' for a single synthesizer",
        )
    # (c) resolved selection_mode == "human" vs explicit --role select=<label>
    if resolved_selection_mode == "human" and "select" in explicit_roles:
        raise SynthConfigError(
            "conflicting-selection-flags",
            "cannot combine '--selection-mode human' with explicit '--role select=<label>'; "
            "human selection pauses for 'aw synth decide' instead of dispatching a selector",
        )
    # (d) at least 2 synthesis sources (N >= 2 or N == 1 with hidden incumbent)
    sources_count = n_participants + (1 if has_hidden_incumbent else 0)
    if resolved_synthesizers and sources_count < 2:
        raise SynthConfigError(
            "synthesizers-requires-multiple-sources",
            "--synthesizers requires at least 2 synthesis sources "
            f"(got {n_participants} participant(s) and "
            f"{'a' if has_hidden_incumbent else 'no'} hidden incumbent)",
        )
    # (e) every synthesizer label present in the active post---only roster
    if resolved_synthesizers:
        active_label_set = {p.label for p in active_participants}
        unknown_syn = [
            lbl for lbl in resolved_synthesizers if lbl not in active_label_set
        ]
        if unknown_syn:
            raise SynthConfigError(
                "invalid-synthesizers",
                f"--synthesizers names participant(s) not in the active roster: "
                f"{unknown_syn} (active roster: {[p.label for p in active_participants]})",
            )

    # allow_uncataloged merge (flag overrides/extends frozen config)
    au_set: List[str] = []
    if frozen is not None and "allow_uncataloged" in frozen:
        for lbl in frozen["allow_uncataloged"]:
            if lbl not in au_set:
                au_set.append(lbl)
    if allow_uncataloged:
        for lbl in allow_uncataloged:
            clean_lbl = validate_participant_label(lbl)
            if clean_lbl not in au_set:
                au_set.append(clean_lbl)
    allow_uncataloged_tuple = tuple(au_set)

    # Resolve stage roles
    resolved_roles = resolve_stage_roles(
        active_participants,
        mode=resolved_mode,
        review_mode=resolved_review,
        roster_roles=roster_spec.roles,
        roster_role_source=roster_source,
        explicit_roles=explicit_roles,
        review_flag_explicit=(review is not None),
        has_hidden_incumbent=has_hidden_incumbent,
        synthesizers=resolved_synthesizers,
        selection_mode=resolved_selection_mode,
        gates=resolved_gates,
    )
    value_sources.update(resolved_roles.sources)

    # Load runner profiles (read-only; NEVER modified)
    if profile_config is not None:
        p_cfg = profile_config
    else:
        try:
            p_cfg = _runner_profiles.load(profiles_path)
        except _runner_profiles.RunnerProfileError as exc:
            raise SynthConfigError(
                "profile-unresolved",
                f"could not load runner-profiles.json: {exc}",
            ) from exc

    # Resolve each participant profile, refuse unsupported ACEs, probe catalogs & capabilities
    catalog_cache: Dict[str, Optional[Tuple[str, ...]]] = {}
    resolved_participants: List[ResolvedParticipant] = []
    warnings: List[str] = []

    for part in active_participants:
        launch = resolve_participant_launch(p_cfg, part.profile)
        if launch.runner not in SUPPORTED_RUNNERS:
            raise SynthConfigError(
                "ace-unsupported",
                f"participant {part.label!r} uses runner {launch.runner!r}, which is deferred "
                "outside release 1 (37jip-mej96 R-12); use '--prepare-only' and "
                "'aw synth import --returns' to run externally.",
            )
        if launch.runner not in catalog_cache:
            catalog_cache[launch.runner] = discover_runner_catalog(
                launch.runner,
                oc_catalog_probe=oc_catalog_probe,
                agy_catalog_probe=agy_catalog_probe,
                subprocess_runner=subprocess_runner,
            )
        cap = assess_participant_capability(
            part,
            launch,
            catalog_models=catalog_cache[launch.runner],
            allow_uncataloged=(part.label in allow_uncataloged_tuple),
            host_capability_checker=host_capability_checker,
        )
        if cap.verdict == "refused":
            raise SynthConfigError(
                "capability-refused",
                f"participant {part.label!r} refused: {cap.detail}",
            )
        if cap.verdict == "catalog-missing" and apply:
            raise SynthConfigError(
                "catalog-missing",
                f"participant {part.label!r} model {launch.model!r} is absent from the "
                f"{launch.runner} catalog; pass '--allow-uncataloged {part.label}' to permit it",
            )
        for w in cap.warnings:
            if w not in warnings:
                warnings.append(w)

        resolved_participants.append(
            ResolvedParticipant(
                label=part.label,
                profile=part.profile,
                model_token=part.model,
                launch=launch,
                capability=cap,
                budget_overrides=part.budget,
                budget_source=budget_base_source,
            )
        )

    # Enforce project policy ceilings & allowed_providers post-resolution (R-18)
    enforce_project_policy(
        policy,
        participants=resolved_participants,
        max_dispatches=resolved_max_dispatches,
    )

    distinct_models = len({p.model_id for p in resolved_participants if p.model_id})
    model_diversity = f"{distinct_models} of {len(resolved_participants)}"
    providers = tuple(dict.fromkeys(p.provider for p in resolved_participants))

    return ResolvedSynthConfig(
        kind=kind,
        mode=resolved_mode,
        gates=resolved_gates,
        commit=resolved_commit,
        concurrency=resolved_concurrency,
        allow_reduced=resolved_allow_reduced,
        refine_cap=resolved_refine_cap,
        synth_refine_cap=resolved_synth_refine_cap,
        max_dispatches=resolved_max_dispatches,
        retry_budget=resolved_retry_budget,
        review=resolved_review,
        verify=resolved_verify,
        participants=tuple(resolved_participants),
        roles=resolved_roles,
        value_sources=value_sources,
        distinct_model_count=distinct_models,
        model_diversity=model_diversity,
        providers=providers,
        allow_uncataloged=allow_uncataloged_tuple,
        policy=policy,
        roster_name=roster_name,
        from_frozen_config=(frozen is not None),
        has_hidden_incumbent=has_hidden_incumbent,
        warnings=tuple(warnings),
        synthesizers=resolved_synthesizers,
        selection_mode=resolved_selection_mode,
    )


# ==================================================================================================
# Preview-by-default `aw synth config ...` operations (E-01.6)
# ==================================================================================================


def _coerce_bool(key: str, raw_value: Any) -> bool:
    if isinstance(raw_value, bool):
        return raw_value
    if isinstance(raw_value, str):
        low = raw_value.strip().lower()
        if low in ("true", "1", "yes", "on"):
            return True
        if low in ("false", "0", "no", "off"):
            return False
    raise SynthConfigError(
        "invalid-config",
        f"invalid boolean value {raw_value!r} for {key!r} (expected true/false)",
    )


def _coerce_int(key: str, raw_value: Any, bounds: Tuple[int, int]) -> int:
    if isinstance(raw_value, bool):
        raise SynthConfigError(
            "invalid-config", f"{key!r} must be an integer, got bool"
        )
    if isinstance(raw_value, int):
        val = raw_value
    elif isinstance(raw_value, str):
        try:
            val = int(raw_value.strip())
        except ValueError as exc:
            raise SynthConfigError(
                "invalid-config", f"invalid integer value {raw_value!r} for {key!r}"
            ) from exc
    else:
        raise SynthConfigError(
            "invalid-config", f"invalid integer value {raw_value!r} for {key!r}"
        )
    return _check_int_range(key, val, bounds)


def _normalize_config_key(key: str) -> Tuple[str, ...]:
    """Normalize shorthand defaults keys or dotted paths into path segments."""
    if not isinstance(key, str) or not key.strip():
        raise SynthConfigError("invalid-config", f"invalid config key {key!r}")
    clean = key.strip()
    if "." not in clean:
        if clean in ALLOWED_DEFAULTS_KEYS:
            return ("defaults", clean)
        raise SynthConfigError(
            "invalid-config",
            f"unknown config key {key!r}; expected a defaults shorthand "
            f"({sorted(ALLOWED_DEFAULTS_KEYS)}) or dotted path (defaults.*, modes.<mode>.*)",
        )
    parts = tuple(clean.split("."))
    if parts[0] == "defaults" and len(parts) == 2 and parts[1] in ALLOWED_DEFAULTS_KEYS:
        return parts
    if (
        parts[0] == "modes"
        and len(parts) == 3
        and parts[1] in ALLOWED_MODES
        and parts[2] in ALLOWED_MODE_KEYS
    ):
        return parts
    raise SynthConfigError(
        "invalid-config",
        f"unknown config key {key!r}; allowed paths are defaults.<key> and modes.<mode>.<key>",
    )


def _guess_starter_token(
    profile: _runner_profiles.LaunchProfile,
    *,
    repo_root: Optional[Path] = None,
) -> Optional[str]:
    """Infer a recognized starter token for `config init` when a profile matches a known model."""
    model_low = (profile.model or "").lower()
    variant_low = (profile.variant or "").lower()
    candidates: List[str] = []
    if "gemini-3.8-flash-high" in model_low or (
        "gemini-3.8-flash" in model_low and variant_low == "high"
    ):
        candidates.append("gemini38flashhigh")
    elif "gemini-3.8-flash" in model_low:
        candidates.append("gemini38flash")
    elif "gpt-6.1-sol" in model_low:
        candidates.append("gpt61solmedium")
    elif "opus-5.5" in model_low or "opus-5-5" in model_low:
        candidates.append("opus55high")
    for tok in candidates:
        res = _research_contract.normalize_model(tok, repo_root=repo_root)
        if res.ok and res.recognized and res.value is not None:
            return res.value
    return None


def _derive_starter_label(profile_name: str, used: set[str]) -> str:
    raw = re.sub(r"[^a-z0-9]", "", profile_name.lower())
    if not raw or not raw[0].isalpha():
        raw = f"p{raw}"
    base = raw[:12]
    if base not in used:
        return base
    for i in range(2, 100):
        cand = f"{base[:10]}{i}"
        if cand not in used:
            return cand
    return f"p{len(used)}"


def config_init(
    *,
    prefs_path: Optional[Path] = None,
    profiles_path: Optional[Path] = None,
    profile_config: Optional[_runner_profiles.ProfileConfig] = None,
    repo_root: Optional[Path] = None,
    oc_catalog_probe: Optional[Callable[[], Optional[Sequence[str]]]] = None,
    subprocess_runner: Optional[Callable[..., Any]] = None,
    apply: bool = False,
) -> ConfigActionResult:
    """Preview (or write with apply=True) a starter synth-preferences.json.

    Never mutates runner-profiles.json. Proposes an OpenCode profile for
    openai/gpt-6.1-sol (variant medium) when present in the OpenCode catalog
    (explicitly labelled as a proposal, never a silent substitute for Codex).
    Sets editable starting hints task_size=small and max_input_tokens=60000 for
    any agy participant whose token starts with 'gemini38flash'.
    """
    target = Path(prefs_path) if prefs_path is not None else preferences_path()
    # Refuse early if an existing file has an unsupported schema version
    if target.is_file():
        existing_version = _on_disk_schema_version(target)
        if (
            existing_version is not None
            and existing_version not in SUPPORTED_SCHEMA_VERSIONS
        ):
            raise SynthConfigError(
                "schema-unsupported",
                f"refusing to initialize over {target}: existing schema_version is "
                f"{existing_version} (supported: {sorted(SUPPORTED_SCHEMA_VERSIONS)})",
            )

    if profile_config is not None:
        p_cfg = profile_config
    else:
        try:
            p_cfg = _runner_profiles.load(profiles_path)
        except _runner_profiles.RunnerProfileError as exc:
            raise SynthConfigError(
                "profile-unresolved",
                f"could not load runner-profiles.json: {exc}",
            ) from exc

    # Probe OpenCode catalog for the Sol proposal (read-only)
    proposals: List[ProfileProposal] = []
    oc_catalog = discover_runner_catalog(
        "oc",
        oc_catalog_probe=oc_catalog_probe,
        subprocess_runner=subprocess_runner,
    )
    has_sol_profile = any(
        prof.runner == "oc" and prof.model == PROPOSED_SOL_MODEL
        for prof in p_cfg.profiles.values()
    )
    if oc_catalog is not None and PROPOSED_SOL_MODEL in set(oc_catalog):
        proposals.append(
            ProfileProposal(
                profile_name=PROPOSED_SOL_PROFILE,
                runner="oc",
                model=PROPOSED_SOL_MODEL,
                variant=PROPOSED_SOL_VARIANT,
                model_token=PROPOSED_SOL_MODEL_LABEL,
                note=(
                    "Proposal (not a silent substitute for Codex; runner-profiles.json is "
                    "not modified): add an OpenCode profile for openai/gpt-6.1-sol "
                    f"(variant {PROPOSED_SOL_VARIANT}) via "
                    f"'aw oc profile add {PROPOSED_SOL_PROFILE} --model {PROPOSED_SOL_MODEL} "
                    f"--variant {PROPOSED_SOL_VARIANT}'."
                    if not has_sol_profile
                    else (
                        "Proposal (not a silent substitute for Codex; existing OpenCode "
                        f"profile found for {PROPOSED_SOL_MODEL})."
                    )
                ),
            )
        )

    starter_participants: List[ParticipantSpec] = []
    used_labels: set[str] = set()
    for prof_name in sorted(p_cfg.profiles.keys()):
        prof = p_cfg.profiles[prof_name]
        if prof.runner not in SUPPORTED_RUNNERS:
            continue
        tok = _guess_starter_token(prof, repo_root=repo_root)
        if tok is None:
            continue
        label = _derive_starter_label(prof_name, used_labels)
        used_labels.add(label)
        budget: Dict[str, Any] = {}
        if prof.runner == "agy" and tok.startswith(GEMINI38FLASH_MODEL_PREFIX):
            budget = dict(GEMINI38FLASH_DEFAULT_BUDGET)
        starter_participants.append(
            ParticipantSpec(
                label=label,
                profile=prof_name,
                model=tok,
                budget=budget,
            )
        )

    defaults: Dict[str, Any] = {
        "mode": "thorough",
        "gates": "exceptions",
        "commit": False,
        "allow_reduced": False,
    }
    rosters: Dict[str, RosterSpec] = {}
    if starter_participants:
        rosters["default"] = RosterSpec(participants=tuple(starter_participants))
        defaults["roster"] = "default"
        defaults["concurrency"] = min(len(starter_participants), 3)

    modes: Dict[str, Dict[str, Any]] = {
        "thorough": {"refine_cap": 3, "synth_refine_cap": 3, "max_dispatches": 40},
        "quick": {"synth_refine_cap": 1, "max_dispatches": 12},
    }
    prefs = SynthPreferences(
        schema_version=SCHEMA_VERSION,
        defaults=defaults,
        rosters=rosters,
        modes=modes,
        source=target,
        present=apply,
    )
    if apply:
        save_preferences(prefs, target, repo_root=repo_root)
        prefs = load_preferences(target, repo_root=repo_root)
    return ConfigActionResult(
        applied=apply,
        path=target,
        preferences=prefs,
        changed=True,
        message=(
            f"wrote starter synth preferences to {target}"
            if apply
            else f"preview starter synth preferences for {target} (pass --apply to write)"
        ),
        proposals=tuple(proposals),
    )


def config_show(
    *,
    repo_root: Path,
    roster: Optional[str] = None,
    prefs_path: Optional[Path] = None,
    profiles_path: Optional[Path] = None,
    profile_config: Optional[_runner_profiles.ProfileConfig] = None,
    aw_home: Optional[Path] = None,
    oc_catalog_probe: Optional[Callable[[], Optional[Sequence[str]]]] = None,
    agy_catalog_probe: Optional[Callable[[], Optional[Sequence[str]]]] = None,
    host_capability_checker: Optional[
        Callable[[str], _host_sandbox.ActionCapabilityVerdict]
    ] = None,
    subprocess_runner: Optional[Callable[..., Any]] = None,
) -> Dict[str, Any]:
    """Inspect user synth preferences, policy, and resolved roster capabilities (read-only)."""
    target = Path(prefs_path) if prefs_path is not None else preferences_path()
    prefs = load_preferences(target, repo_root=repo_root)
    policy = load_project_policy(repo_root, aw_home=aw_home)
    out: Dict[str, Any] = {
        "preferences_path": str(target),
        "preferences_present": prefs.present,
        "preferences": prefs.to_document(),
        "policy_present": policy.present,
        "policy": policy.to_dict(),
        "resolved": None,
    }
    effective_roster = roster if roster is not None else prefs.defaults.get("roster")
    if effective_roster is not None:
        resolved = resolve_synth_config(
            repo_root=repo_root,
            roster=effective_roster,
            prefs_path=target,
            profiles_path=profiles_path,
            profile_config=profile_config,
            aw_home=aw_home,
            oc_catalog_probe=oc_catalog_probe,
            agy_catalog_probe=agy_catalog_probe,
            host_capability_checker=host_capability_checker,
            subprocess_runner=subprocess_runner,
            apply=False,
        )
        out["resolved"] = resolved.to_dict()
    return out


def config_set(
    key: str,
    raw_value: Any,
    *,
    prefs_path: Optional[Path] = None,
    repo_root: Optional[Path] = None,
    apply: bool = False,
) -> ConfigActionResult:
    """Preview or apply `aw synth config set <key> <value>` (user preferences file only)."""
    target = Path(prefs_path) if prefs_path is not None else preferences_path()
    prefs = load_preferences(target, repo_root=repo_root)
    parts = _normalize_config_key(key)
    doc = copy.deepcopy(prefs.to_document())

    if parts[0] == "defaults":
        sub = parts[1]
        defaults = dict(doc.get("defaults", {}))
        if sub == "roster":
            val: Any = validate_roster_name(raw_value)
            if val not in prefs.rosters:
                raise SynthConfigError(
                    "invalid-config",
                    f"defaults.roster references unknown roster {val!r} "
                    f"(known rosters: {sorted(prefs.rosters.keys())})",
                )
        elif sub == "mode":
            if not isinstance(raw_value, str) or raw_value.strip() not in ALLOWED_MODES:
                raise SynthConfigError(
                    "invalid-config",
                    f"defaults.mode must be one of {list(ALLOWED_MODES)}, got {raw_value!r}",
                )
            val = raw_value.strip()
        elif sub == "gates":
            if not isinstance(raw_value, str) or raw_value.strip() not in ALLOWED_GATES:
                raise SynthConfigError(
                    "invalid-config",
                    f"defaults.gates must be one of {list(ALLOWED_GATES)}, got {raw_value!r}",
                )
            val = raw_value.strip()
        elif sub in ("commit", "allow_reduced"):
            val = _coerce_bool(f"defaults.{sub}", raw_value)
        elif sub == "concurrency":
            val = _coerce_int("defaults.concurrency", raw_value, CONCURRENCY_BOUNDS)
        else:  # pragma: no cover - defensive
            raise SynthConfigError("invalid-config", f"unsupported key {key!r}")
        defaults[sub] = val
        doc["defaults"] = defaults
    else:
        _, mode_name, sub = parts
        modes = dict(doc.get("modes", {}))
        mode_map = dict(modes.get(mode_name, {}))
        if sub == "refine_cap":
            mode_map[sub] = _coerce_int(
                f"modes.{mode_name}.{sub}", raw_value, REFINE_CAP_BOUNDS
            )
        elif sub == "synth_refine_cap":
            mode_map[sub] = _coerce_int(
                f"modes.{mode_name}.{sub}", raw_value, SYNTH_REFINE_CAP_BOUNDS
            )
        elif sub == "max_dispatches":
            mode_map[sub] = _coerce_int(
                f"modes.{mode_name}.{sub}", raw_value, MAX_DISPATCHES_BOUNDS
            )
        elif sub == "retry_budget":
            mode_map[sub] = _coerce_int(
                f"modes.{mode_name}.{sub}", raw_value, RETRY_BUDGET_BOUNDS
            )
        elif sub == "review":
            if (
                not isinstance(raw_value, str)
                or raw_value.strip() not in ALLOWED_REVIEW_MODES
            ):
                raise SynthConfigError(
                    "invalid-config",
                    f"modes.{mode_name}.review must be one of {list(ALLOWED_REVIEW_MODES)}, "
                    f"got {raw_value!r}",
                )
            mode_map[sub] = raw_value.strip()
        modes[mode_name] = mode_map
        doc["modes"] = modes

    updated = from_document(
        doc, source=target, present=prefs.present, repo_root=repo_root
    )
    if apply:
        save_preferences(updated, target, repo_root=repo_root)
        updated = load_preferences(target, repo_root=repo_root)
    dotted = ".".join(parts)
    return ConfigActionResult(
        applied=apply,
        path=target,
        preferences=updated,
        changed=True,
        message=(
            f"set {dotted} in {target}"
            if apply
            else f"preview: would set {dotted} in {target} (pass --apply to write)"
        ),
    )


def config_unset(
    key: str,
    *,
    prefs_path: Optional[Path] = None,
    repo_root: Optional[Path] = None,
    apply: bool = False,
) -> ConfigActionResult:
    """Preview or apply `aw synth config unset <key>`."""
    target = Path(prefs_path) if prefs_path is not None else preferences_path()
    prefs = load_preferences(target, repo_root=repo_root)
    parts = _normalize_config_key(key)
    doc = copy.deepcopy(prefs.to_document())
    changed = False

    if parts[0] == "defaults":
        sub = parts[1]
        defaults = dict(doc.get("defaults", {}))
        if sub in defaults:
            defaults.pop(sub)
            changed = True
        if defaults:
            doc["defaults"] = defaults
        else:
            doc.pop("defaults", None)
    else:
        _, mode_name, sub = parts
        modes = dict(doc.get("modes", {}))
        mode_map = dict(modes.get(mode_name, {}))
        if sub in mode_map:
            mode_map.pop(sub)
            changed = True
        if mode_map:
            modes[mode_name] = mode_map
        else:
            modes.pop(mode_name, None)
        if modes:
            doc["modes"] = modes
        else:
            doc.pop("modes", None)

    updated = from_document(
        doc, source=target, present=prefs.present, repo_root=repo_root
    )
    if apply and changed:
        save_preferences(updated, target, repo_root=repo_root)
        updated = load_preferences(target, repo_root=repo_root)
    dotted = ".".join(parts)
    return ConfigActionResult(
        applied=apply,
        path=target,
        preferences=updated,
        changed=changed,
        message=(
            f"unset {dotted} in {target}"
            if apply
            else f"preview: would unset {dotted} in {target} (pass --apply to write)"
        ),
    )


def config_roster_set(
    name: str,
    participants: Sequence[str | ParticipantSpec | Mapping[str, Any]],
    *,
    roles: Optional[Sequence[str] | Mapping[str, str]] = None,
    budgets: Optional[Mapping[str, Mapping[str, Any]]] = None,
    set_default: bool = False,
    prefs_path: Optional[Path] = None,
    profiles_path: Optional[Path] = None,
    profile_config: Optional[_runner_profiles.ProfileConfig] = None,
    repo_root: Optional[Path] = None,
    oc_catalog_probe: Optional[Callable[[], Optional[Sequence[str]]]] = None,
    agy_catalog_probe: Optional[Callable[[], Optional[Sequence[str]]]] = None,
    host_capability_checker: Optional[
        Callable[[str], _host_sandbox.ActionCapabilityVerdict]
    ] = None,
    subprocess_runner: Optional[Callable[..., Any]] = None,
    apply: bool = False,
) -> ConfigActionResult:
    """Preview or apply `aw synth config roster set <name> ...`."""
    clean_name = validate_roster_name(name)
    target = Path(prefs_path) if prefs_path is not None else preferences_path()
    prefs = load_preferences(target, repo_root=repo_root)

    parsed_parts: List[Dict[str, Any]] = []
    for item in participants:
        if isinstance(item, ParticipantSpec):
            p_spec = item
        elif isinstance(item, str):
            p_spec = parse_participant_spec(item, repo_root=repo_root)
        elif isinstance(item, Mapping):
            entry = dict(item)
            p_spec = ParticipantSpec(
                label=validate_participant_label(entry.get("label")),
                profile=_runner_profiles.validate_profile_name(
                    str(entry.get("profile", ""))
                ),
                model=validate_model_token(entry.get("model"), repo_root=repo_root),
                budget=validate_budget_dict(entry.get("budget")),
            )
        else:
            raise SynthConfigError(
                "invalid-config",
                f"invalid participant entry {item!r}",
            )
        p_doc = p_spec.to_document()
        if budgets and p_spec.label in budgets:
            merged_b = dict(p_doc.get("budget", {}))
            merged_b.update(validate_budget_dict(budgets[p_spec.label]))
            p_doc["budget"] = merged_b
        parsed_parts.append(p_doc)

    parsed_roles = parse_role_overrides(roles)
    roster_doc: Dict[str, Any] = {"participants": parsed_parts}
    if parsed_roles:
        roster_doc["roles"] = parsed_roles
    roster_spec = _parse_roster_spec(clean_name, roster_doc, repo_root=repo_root)

    # Validate profile resolution and supported runners
    if profile_config is not None:
        p_cfg = profile_config
    else:
        try:
            p_cfg = _runner_profiles.load(profiles_path)
        except _runner_profiles.RunnerProfileError as exc:
            raise SynthConfigError(
                "profile-unresolved",
                f"could not load runner-profiles.json: {exc}",
            ) from exc

    catalog_cache: Dict[str, Optional[Tuple[str, ...]]] = {}
    cap_rows: List[ParticipantCapability] = []
    warnings: List[str] = []
    for part in roster_spec.participants:
        launch = resolve_participant_launch(p_cfg, part.profile)
        if launch.runner not in SUPPORTED_RUNNERS:
            raise SynthConfigError(
                "ace-unsupported",
                f"participant {part.label!r} uses runner {launch.runner!r}, which is deferred "
                "outside release 1 (37jip-mej96 R-12); use '--prepare-only' and "
                "'aw synth import --returns'",
            )
        if launch.runner not in catalog_cache:
            catalog_cache[launch.runner] = discover_runner_catalog(
                launch.runner,
                oc_catalog_probe=oc_catalog_probe,
                agy_catalog_probe=agy_catalog_probe,
                subprocess_runner=subprocess_runner,
            )
        cap = assess_participant_capability(
            part,
            launch,
            catalog_models=catalog_cache[launch.runner],
            host_capability_checker=host_capability_checker,
        )
        cap_rows.append(cap)
        for w in cap.warnings:
            if w not in warnings:
                warnings.append(w)

    doc = copy.deepcopy(prefs.to_document())
    rosters_map = dict(doc.get("rosters", {}))
    rosters_map[clean_name] = roster_spec.to_document()
    doc["rosters"] = rosters_map
    if set_default:
        defaults = dict(doc.get("defaults", {}))
        defaults["roster"] = clean_name
        doc["defaults"] = defaults

    updated = from_document(
        doc, source=target, present=prefs.present, repo_root=repo_root
    )
    if apply:
        save_preferences(updated, target, repo_root=repo_root)
        updated = load_preferences(target, repo_root=repo_root)

    return ConfigActionResult(
        applied=apply,
        path=target,
        preferences=updated,
        changed=True,
        message=(
            f"roster {clean_name!r} saved to {target}"
            if apply
            else f"preview: would save roster {clean_name!r} to {target} (pass --apply to write)"
        ),
        capabilities=tuple(cap_rows),
        warnings=tuple(warnings),
    )


def config_roster_rm(
    name: str,
    *,
    prefs_path: Optional[Path] = None,
    repo_root: Optional[Path] = None,
    apply: bool = False,
) -> ConfigActionResult:
    """Preview or apply `aw synth config roster rm <name>`, clearing defaults.roster if default."""
    clean_name = validate_roster_name(name)
    target = Path(prefs_path) if prefs_path is not None else preferences_path()
    prefs = load_preferences(target, repo_root=repo_root)
    if clean_name not in prefs.rosters:
        raise SynthConfigError(
            "roster-not-found",
            f"no synth roster named {clean_name!r} (known rosters: {sorted(prefs.rosters.keys())})",
        )

    doc = copy.deepcopy(prefs.to_document())
    rosters_map = dict(doc.get("rosters", {}))
    rosters_map.pop(clean_name, None)
    if rosters_map:
        doc["rosters"] = rosters_map
    else:
        doc.pop("rosters", None)

    defaults = dict(doc.get("defaults", {}))
    if defaults.get("roster") == clean_name:
        defaults.pop("roster", None)
    if defaults:
        doc["defaults"] = defaults
    else:
        doc.pop("defaults", None)

    updated = from_document(
        doc, source=target, present=prefs.present, repo_root=repo_root
    )
    if apply:
        save_preferences(updated, target, repo_root=repo_root)
        updated = load_preferences(target, repo_root=repo_root)

    return ConfigActionResult(
        applied=apply,
        path=target,
        preferences=updated,
        changed=True,
        message=(
            f"removed roster {clean_name!r} from {target}"
            if apply
            else f"preview: would remove roster {clean_name!r} from {target} (pass --apply to write)"
        ),
    )
