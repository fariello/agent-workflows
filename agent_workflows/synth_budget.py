"""Participant token budgets, OpenCode limit discovery, dispatch math, NN bounds, and gates.

Implements specification ``37jip-mej96`` budget and planning requirements (``R-38``,
``R-38a``, ``R-50``, ``R-51``, ``R-55``, ``R-56``, ``R-93``, ``R-96a``, ``R-122``).

Pure stdlib except for existing ``agent_workflows`` seams:
- ``artifact_naming.parse_clustered_prefix`` for scanning Set order numbers (``NN``);
- ``oc_models.strip_ansi`` and ``oc_models.FORBIDDEN_CATALOG_FLAGS`` for read-only
  ``opencode models --verbose`` discovery;
- ``record_placement.resolve_type_dir`` and ``research_contract.resolve_research_root`` /
  ``companion_owner_stem`` for cross-tree ``NN`` discovery;
- ``synth_config`` types, vocabularies, and refusal error base class.
"""

from __future__ import annotations

import json
import math
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import (
    Any,
    Callable,
    Dict,
    List,
    Mapping,
    NamedTuple,
    Optional,
    Sequence,
    Tuple,
)

from agent_workflows import artifact_naming as _artifact_naming
from agent_workflows import oc_models as _oc_models
from agent_workflows import record_placement as _record_placement
from agent_workflows import research_contract as _research_contract
from agent_workflows import synth_config as _synth_config

# ==================================================================================================
# Constants
# ==================================================================================================

FALLBACK_MAX_INPUT_TOKENS = 32000
FALLBACK_MAX_OUTPUT_TOKENS = 8000
DEFAULT_RESERVE_FRACTION = 0.5
MIN_RESERVE_FRACTION = 0.1
MAX_RESERVE_FRACTION = 0.9
DEFAULT_TASK_SIZE = "normal"
DEFAULT_READ_FACTOR = 0.25
SMALL_TASK_OBLIGATION_LIMIT = 12

MAX_FILENAME_BYTES = 240
WORST_CASE_ID_BYTES = 11  # Mnemonic artifact ID width (e.g. "28quq-num96")

VERBOSE_LIMITS_TIMEOUT = 30.0

_HEADER_MODEL_RE = re.compile(
    r"^[A-Za-z0-9][A-Za-z0-9._+:-]*(?:/[A-Za-z0-9][A-Za-z0-9._+:-]*)+$"
)


# ==================================================================================================
# Error class
# ==================================================================================================


class SynthBudgetError(_synth_config.SynthConfigError):
    """Fail-closed refusal for synth budget, dispatch ceiling, NN, or filename checks."""


# ==================================================================================================
# Data records
# ==================================================================================================


class DiscoveredLimits(NamedTuple):
    """Result of probing a runner for model input/output token limits."""

    input_tokens: Optional[int]
    output_tokens: Optional[int]
    source: str  # "discovered" | "fallback"
    reason: str = ""

    @property
    def available(self) -> bool:
        return (
            self.source == "discovered"
            and self.input_tokens is not None
            and self.output_tokens is not None
        )


@dataclass(frozen=True)
class ParticipantBudget:
    """Resolved token budget for one participant with per-field value-source provenance."""

    label: str
    max_input_tokens: int
    max_output_tokens: int
    reserve_fraction: float
    task_size: str
    sources: Mapping[str, str]
    discovered_input_limit: Optional[int] = None
    discovered_output_limit: Optional[int] = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "sources", MappingProxyType(dict(self.sources)))

    @property
    def usable_input_tokens(self) -> float:
        return self.max_input_tokens * (1.0 - self.reserve_fraction)

    def format_limits_display(self) -> str:
        in_src = self.sources.get("max_input_tokens", "fallback")
        out_src = self.sources.get("max_output_tokens", "fallback")
        if in_src == out_src:
            return f"{self.max_input_tokens}/{self.max_output_tokens} ({in_src})"
        return (
            f"{self.max_input_tokens} ({in_src})/"
            f"{self.max_output_tokens} ({out_src})"
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "label": self.label,
            "max_input_tokens": self.max_input_tokens,
            "max_output_tokens": self.max_output_tokens,
            "reserve_fraction": self.reserve_fraction,
            "task_size": self.task_size,
            "sources": dict(self.sources),
            "discovered_input_limit": self.discovered_input_limit,
            "discovered_output_limit": self.discovered_output_limit,
            "display": self.format_limits_display(),
        }


@dataclass(frozen=True)
class PacketEstimate:
    """Heuristic token estimate and unit-splitting decision for one participant packet."""

    label: str
    stage: str
    prompt_bytes: int
    inline_bytes: int
    repo_files_bytes: int
    read_factor: float
    effective_bytes: float
    estimated_tokens: int
    usable_input_tokens: float
    fits: bool
    should_split: bool
    split_reason: Optional[str]
    planned_units: int
    obligation_count: int
    estimate_label: str = "heuristic"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "label": self.label,
            "stage": self.stage,
            "prompt_bytes": self.prompt_bytes,
            "inline_bytes": self.inline_bytes,
            "repo_files_bytes": self.repo_files_bytes,
            "read_factor": self.read_factor,
            "effective_bytes": self.effective_bytes,
            "estimated_tokens": self.estimated_tokens,
            "usable_input_tokens": self.usable_input_tokens,
            "fits": self.fits,
            "should_split": self.should_split,
            "split_reason": self.split_reason,
            "planned_units": self.planned_units,
            "obligation_count": self.obligation_count,
            "estimate_label": self.estimate_label,
        }


@dataclass(frozen=True)
class DispatchPlan:
    """Exact worst-case, ceiling, and minimum dispatch arithmetic (37jip-mej96 Section 3.4)."""

    mode: str
    kind: str
    participant_count: int
    unit_counts: Tuple[int, ...]
    split_flags: Tuple[bool, ...]
    synthesis: bool
    verify: bool
    research: bool
    refine_cap: int
    synth_refine_cap: int
    retry_budget: int
    max_dispatches: int
    concurrency: int
    quality_dispatches: int  # Q
    worst_case_dispatches: int  # W
    effective_ceiling: int  # min(W, max_dispatches)
    minimum_dispatches: int  # M
    thorough_worst_case: Optional[int] = None
    warnings: Tuple[str, ...] = ()
    synthesizer_count: int = 1
    selector_dispatch: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "mode": self.mode,
            "kind": self.kind,
            "participant_count": self.participant_count,
            "unit_counts": list(self.unit_counts),
            "split_flags": list(self.split_flags),
            "synthesis": self.synthesis,
            "verify": self.verify,
            "research": self.research,
            "refine_cap": self.refine_cap,
            "synth_refine_cap": self.synth_refine_cap,
            "retry_budget": self.retry_budget,
            "max_dispatches": self.max_dispatches,
            "concurrency": self.concurrency,
            "Q": self.quality_dispatches,
            "W": self.worst_case_dispatches,
            "effective_ceiling": self.effective_ceiling,
            "M": self.minimum_dispatches,
            "thorough_worst_case": self.thorough_worst_case,
            "synthesizer_count": self.synthesizer_count,
            "selector_dispatch": self.selector_dispatch,
            "warnings": list(self.warnings),
        }


@dataclass(frozen=True)
class NNPlan:
    """Set order (NN) capacity planning across research and specs trees (R-93)."""

    set_id: str
    highest_existing_nn: Optional[int]
    max_records: int
    start_nn: int
    end_nn: int
    reused_candidates: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "set_id": self.set_id,
            "highest_existing_nn": self.highest_existing_nn,
            "max_records": self.max_records,
            "start_nn": self.start_nn,
            "end_nn": self.end_nn,
            "range": f"{self.start_nn:02d}..{self.end_nn:02d}",
            "reused_candidates": self.reused_candidates,
        }


@dataclass(frozen=True)
class FilenameCheckResult:
    """Result of checking every derived filename against the 240-byte UTF-8 ceiling (R-96a)."""

    checked_count: int
    longest_filename: str
    max_byte_length: int
    limit_bytes: int = MAX_FILENAME_BYTES

    def to_dict(self) -> Dict[str, Any]:
        return {
            "checked_count": self.checked_count,
            "longest_filename": self.longest_filename,
            "max_byte_length": self.max_byte_length,
            "limit_bytes": self.limit_bytes,
        }


@dataclass(frozen=True)
class GateCheckpoint:
    """One planned human stage-gate pause under --gates each (R-120, R-122)."""

    name: str  # "before-synthesize" | "before-finalize"
    stage_before: str  # "synthesize" | "finalize"
    awaited_slots: Tuple[str, ...]
    description: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "stage_before": self.stage_before,
            "awaited_slots": list(self.awaited_slots),
            "description": self.description,
        }


@dataclass(frozen=True)
class SynthExecutionPlan:
    """Complete pre-apply execution plan combining resolved config, budgets, math, NN, and gates."""

    config: _synth_config.ResolvedSynthConfig
    set_id: str
    slug: str
    date_str: str
    budgets: Mapping[str, ParticipantBudget]
    packets: Mapping[str, PacketEstimate]
    dispatches: DispatchPlan
    nn_plan: NNPlan
    filename_check: FilenameCheckResult
    gates: Tuple[GateCheckpoint, ...]
    warnings: Tuple[str, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "budgets", MappingProxyType(dict(self.budgets)))
        object.__setattr__(self, "packets", MappingProxyType(dict(self.packets)))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "set_id": self.set_id,
            "slug": self.slug,
            "date": self.date_str,
            "config": self.config.to_dict(),
            "budgets": {k: v.to_dict() for k, v in self.budgets.items()},
            "packets": {k: v.to_dict() for k, v in self.packets.items()},
            "dispatches": self.dispatches.to_dict(),
            "nn_plan": self.nn_plan.to_dict(),
            "filename_check": self.filename_check.to_dict(),
            "gates": [g.to_dict() for g in self.gates],
            "warnings": list(self.warnings),
        }


# ==================================================================================================
# 1 & 2. OpenCode verbose limit discovery & participant budget resolution (R-50, R-55)
# ==================================================================================================


def _positive_int(val: Any) -> Optional[int]:
    if isinstance(val, bool) or not isinstance(val, int) or val <= 0:
        return None
    return val


def _extract_limit_pair(obj: Mapping[str, Any]) -> Optional[Tuple[int, int]]:
    """Extract (input_tokens, output_tokens) from a model info dict containing 'limit'."""
    limit = obj.get("limit")
    if not isinstance(limit, Mapping):
        return None
    output_lim = _positive_int(limit.get("output"))
    if output_lim is None:
        return None
    input_lim = _positive_int(limit.get("input"))
    if input_lim is None:
        context_lim = _positive_int(limit.get("context"))
        if context_lim is not None and context_lim - output_lim > 0:
            input_lim = context_lim - output_lim
    if input_lim is None:
        return None
    return (input_lim, output_lim)


def _record_model_entry(
    results: Dict[str, Tuple[int, int]],
    header_id: Optional[str],
    obj: Mapping[str, Any],
) -> None:
    pair = _extract_limit_pair(obj)
    if pair is None:
        return
    if header_id:
        results[header_id] = pair
    raw_id = obj.get("id")
    raw_provider = obj.get("providerID") or obj.get("provider")
    if isinstance(raw_id, str) and raw_id.strip():
        clean_id = raw_id.strip()
        if "/" in clean_id:
            results[clean_id] = pair
            if (
                isinstance(raw_provider, str)
                and raw_provider.strip()
                and not clean_id.startswith(f"{raw_provider.strip()}/")
            ):
                results[f"{raw_provider.strip()}/{clean_id}"] = pair
        elif isinstance(raw_provider, str) and raw_provider.strip():
            results[f"{raw_provider.strip()}/{clean_id}"] = pair


def parse_opencode_verbose_limits(text: str) -> Dict[str, Tuple[int, int]]:
    """Parse `opencode models --verbose` stdout into {provider/model: (input, output)}.

    Supports:
    - OpenCode's header-line (`provider/model`) followed by a multi-line JSON object block
      (measured in 14tek-feh52 V-14);
    - JSON list of model objects;
    - JSON dict mapping `provider/model` -> model object (or `{"models": [...]}`).
    """
    cleaned = _oc_models.strip_ansi(text or "").strip()
    if not cleaned:
        return {}

    results: Dict[str, Tuple[int, int]] = {}

    # Try whole-document JSON first (list or dict fixtures)
    if cleaned[0] in ("[", "{"):
        try:
            decoded = json.loads(cleaned)
        except ValueError:
            decoded = None
        if isinstance(decoded, list):
            for entry in decoded:
                if isinstance(entry, Mapping):
                    _record_model_entry(results, None, entry)
            return results
        if isinstance(decoded, Mapping):
            if isinstance(decoded.get("models"), list):
                for entry in decoded["models"]:
                    if isinstance(entry, Mapping):
                        _record_model_entry(results, None, entry)
                return results
            if "limit" in decoded and isinstance(decoded.get("limit"), Mapping):
                _record_model_entry(results, None, decoded)
                return results
            for key, val in decoded.items():
                if isinstance(key, str) and isinstance(val, Mapping):
                    _record_model_entry(results, key.strip(), val)
            return results

    # Header-line + JSON-block stream parser (OpenCode real `--verbose` output)
    decoder = json.JSONDecoder()
    pos = 0
    length = len(cleaned)
    current_header: Optional[str] = None

    while pos < length:
        # Skip whitespace
        while pos < length and cleaned[pos].isspace():
            pos += 1
        if pos >= length:
            break

        if cleaned[pos] == "{":
            try:
                obj, end_pos = decoder.raw_decode(cleaned, pos)
            except ValueError:
                # Advance past this line to avoid infinite loop on malformed block
                nl = cleaned.find("\n", pos)
                pos = length if nl == -1 else nl + 1
                current_header = None
                continue
            if isinstance(obj, Mapping):
                _record_model_entry(results, current_header, obj)
            current_header = None
            pos = end_pos
            continue

        nl = cleaned.find("\n", pos)
        line_end = length if nl == -1 else nl
        line = cleaned[pos:line_end].strip()
        pos = length if nl == -1 else nl + 1

        if _HEADER_MODEL_RE.match(line):
            current_header = line
        elif line:
            # Some outputs may put header + inline JSON or unrelated banner text
            tok = line.split(None, 1)[0]
            if _HEADER_MODEL_RE.match(tok):
                current_header = tok

    return results


def discover_opencode_limits(
    model_id: str,
    *,
    opencode: str = "opencode",
    timeout: float = VERBOSE_LIMITS_TIMEOUT,
    runner: Optional[Callable[..., Any]] = None,
) -> DiscoveredLimits:
    """Probe `opencode models --verbose` read-only for model_id's token limits (R-55)."""
    argv = [str(opencode), "models", "--verbose"]
    for tok in argv:
        if tok in _oc_models.FORBIDDEN_CATALOG_FLAGS:
            raise SynthBudgetError(
                "invalid-config",
                f"refusing forbidden flag {tok!r} in OpenCode limit discovery",
            )
    run = subprocess.run if runner is None else runner
    try:
        proc = run(
            argv,
            capture_output=True,
            text=True,
            timeout=timeout,
            shell=False,
            check=False,
        )
    except FileNotFoundError:
        return DiscoveredLimits(None, None, "fallback", "opencode executable not found")
    except subprocess.TimeoutExpired:
        return DiscoveredLimits(
            None, None, "fallback", "opencode models --verbose timed out"
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return DiscoveredLimits(
            None, None, "fallback", f"probe error: {type(exc).__name__}"
        )

    if getattr(proc, "returncode", 1) != 0:
        return DiscoveredLimits(
            None,
            None,
            "fallback",
            f"opencode models --verbose exited {getattr(proc, 'returncode', 1)}",
        )
    parsed = parse_opencode_verbose_limits(getattr(proc, "stdout", "") or "")
    if model_id in parsed:
        in_tok, out_tok = parsed[model_id]
        return DiscoveredLimits(in_tok, out_tok, "discovered", "")
    return DiscoveredLimits(
        None, None, "fallback", f"no valid limits discovered for {model_id!r}"
    )


def discover_participant_limits(
    runner_name: str,
    model_id: str,
    *,
    opencode_limits_probe: Optional[Callable[[str], DiscoveredLimits]] = None,
    subprocess_runner: Optional[Callable[..., Any]] = None,
) -> DiscoveredLimits:
    """Discover limits for a participant; always falls back for `agy` (37jip-mej96 FND-15)."""
    if runner_name != "oc":
        return DiscoveredLimits(
            None,
            None,
            "fallback",
            f"runner {runner_name!r} does not publish token limits",
        )
    if opencode_limits_probe is not None:
        return opencode_limits_probe(model_id)
    return discover_opencode_limits(model_id, runner=subprocess_runner)


def parse_budget_flags(
    raw_flags: Optional[Sequence[str]],
    valid_labels: Sequence[str],
) -> Dict[str, Dict[str, Any]]:
    """Parse repeatable '--budget <label>:<key>=<value>' flags into per-label dicts (R-50)."""
    if not raw_flags:
        return {}
    label_set = set(valid_labels)
    parsed: Dict[str, Dict[str, Any]] = {}
    for item in raw_flags:
        if not isinstance(item, str) or ":" not in item or "=" not in item:
            raise SynthBudgetError(
                "invalid-budget",
                f"--budget {item!r} must have form '<label>:<key>=<value>'",
            )
        label_raw, rest = item.split(":", 1)
        if "=" not in rest:
            raise SynthBudgetError(
                "invalid-budget",
                f"--budget {item!r} must have form '<label>:<key>=<value>'",
            )
        key_raw, val_raw = rest.split("=", 1)
        label = label_raw.strip()
        key = key_raw.strip()
        val_str = val_raw.strip()
        if label not in label_set:
            raise SynthBudgetError(
                "invalid-budget",
                f"--budget names unknown participant {label!r} (active labels: {sorted(label_set)})",
            )
        if key not in _synth_config.ALLOWED_BUDGET_KEYS:
            raise SynthBudgetError(
                "invalid-budget",
                f"--budget key {key!r} is invalid (allowed: {sorted(_synth_config.ALLOWED_BUDGET_KEYS)})",
            )
        if key == "task_size":
            if val_str not in _synth_config.ALLOWED_TASK_SIZES:
                raise SynthBudgetError(
                    "invalid-budget",
                    f"--budget {label}:task_size must be one of "
                    f"{list(_synth_config.ALLOWED_TASK_SIZES)}, got {val_str!r}",
                )
            coerced: Any = val_str
        elif key in ("max_input_tokens", "max_output_tokens"):
            try:
                coerced = int(val_str)
            except ValueError as exc:
                raise SynthBudgetError(
                    "invalid-budget",
                    f"--budget {label}:{key} must be a positive integer, got {val_str!r}",
                ) from exc
            if coerced <= 0:
                raise SynthBudgetError(
                    "invalid-budget",
                    f"--budget {label}:{key} must be a positive integer, got {coerced}",
                )
        elif key == "reserve_fraction":
            try:
                coerced = float(val_str)
            except ValueError as exc:
                raise SynthBudgetError(
                    "invalid-budget",
                    f"--budget {label}:reserve_fraction must be a number in "
                    f"[{MIN_RESERVE_FRACTION:g}, {MAX_RESERVE_FRACTION:g}], got {val_str!r}",
                ) from exc
            if not (MIN_RESERVE_FRACTION <= coerced <= MAX_RESERVE_FRACTION):
                raise SynthBudgetError(
                    "invalid-budget",
                    f"--budget {label}:reserve_fraction must be in "
                    f"[{MIN_RESERVE_FRACTION:g}, {MAX_RESERVE_FRACTION:g}], got {coerced:g}",
                )
        else:  # pragma: no cover - defensive
            raise SynthBudgetError("invalid-budget", f"unsupported budget key {key!r}")
        parsed.setdefault(label, {})[key] = coerced
    return parsed


def resolve_participant_budget(
    participant: _synth_config.ResolvedParticipant,
    *,
    flag_overrides: Optional[Mapping[str, Any]] = None,
    discovered: Optional[DiscoveredLimits] = None,
) -> ParticipantBudget:
    """Resolve one participant's budget with precedence flag > roster/config > discovered > fallback."""
    try:
        flags = _synth_config.validate_budget_dict(
            flag_overrides,
            context=f"--budget {participant.label}",
            error_code="invalid-budget",
        )
        roster_b = _synth_config.validate_budget_dict(
            participant.budget_overrides,
            context=f"roster budget {participant.label}",
            error_code="invalid-budget",
        )
    except _synth_config.SynthConfigError as exc:
        raise SynthBudgetError(
            exc.code, exc.message, exit_code=exc.exit_code, detail=exc.detail
        ) from exc
    roster_src = participant.budget_source or "roster"
    disc = discovered or DiscoveredLimits(None, None, "fallback")

    sources: Dict[str, str] = {}

    # max_input_tokens
    if "max_input_tokens" in flags:
        max_input = int(flags["max_input_tokens"])
        sources["max_input_tokens"] = "flag"
    elif "max_input_tokens" in roster_b:
        max_input = int(roster_b["max_input_tokens"])
        sources["max_input_tokens"] = roster_src
    elif disc.available and disc.input_tokens is not None:
        max_input = disc.input_tokens
        sources["max_input_tokens"] = "discovered"
    else:
        max_input = FALLBACK_MAX_INPUT_TOKENS
        sources["max_input_tokens"] = "fallback"

    # max_output_tokens
    if "max_output_tokens" in flags:
        max_output = int(flags["max_output_tokens"])
        sources["max_output_tokens"] = "flag"
    elif "max_output_tokens" in roster_b:
        max_output = int(roster_b["max_output_tokens"])
        sources["max_output_tokens"] = roster_src
    elif disc.available and disc.output_tokens is not None:
        max_output = disc.output_tokens
        sources["max_output_tokens"] = "discovered"
    else:
        max_output = FALLBACK_MAX_OUTPUT_TOKENS
        sources["max_output_tokens"] = "fallback"

    # Refuse configured budget exceeding discovered OpenCode limits (E-03.2)
    if (
        disc.available
        and disc.input_tokens is not None
        and max_input > disc.input_tokens
    ):
        raise SynthBudgetError(
            "budget-exceeds-limit",
            f"participant {participant.label!r} max_input_tokens ({max_input}) exceeds "
            f"discovered limit ({disc.input_tokens}) for {participant.model_id!r}",
        )
    if (
        disc.available
        and disc.output_tokens is not None
        and max_output > disc.output_tokens
    ):
        raise SynthBudgetError(
            "budget-exceeds-limit",
            f"participant {participant.label!r} max_output_tokens ({max_output}) exceeds "
            f"discovered limit ({disc.output_tokens}) for {participant.model_id!r}",
        )

    # reserve_fraction
    if "reserve_fraction" in flags:
        reserve_fraction = float(flags["reserve_fraction"])
        sources["reserve_fraction"] = "flag"
    elif "reserve_fraction" in roster_b:
        reserve_fraction = float(roster_b["reserve_fraction"])
        sources["reserve_fraction"] = roster_src
    else:
        reserve_fraction = DEFAULT_RESERVE_FRACTION
        sources["reserve_fraction"] = "builtin"

    # task_size
    if "task_size" in flags:
        task_size = str(flags["task_size"])
        sources["task_size"] = "flag"
    elif "task_size" in roster_b:
        task_size = str(roster_b["task_size"])
        sources["task_size"] = roster_src
    else:
        task_size = DEFAULT_TASK_SIZE
        sources["task_size"] = "builtin"

    return ParticipantBudget(
        label=participant.label,
        max_input_tokens=max_input,
        max_output_tokens=max_output,
        reserve_fraction=reserve_fraction,
        task_size=task_size,
        sources=sources,
        discovered_input_limit=disc.input_tokens if disc.available else None,
        discovered_output_limit=disc.output_tokens if disc.available else None,
    )


# ==================================================================================================
# 3. Heuristic packet estimation & unit-splitting planner (R-51, R-52, R-56)
# ==================================================================================================


def estimate_packet_tokens(
    *,
    prompt_bytes: int,
    inline_bytes: int = 0,
    repo_files_bytes: int = 0,
    read_factor: float = DEFAULT_READ_FACTOR,
) -> int:
    """Estimate packet tokens as ceil((prompt + inline + read_factor * repo_files) / 4) (R-51)."""
    for name, val in (
        ("prompt_bytes", prompt_bytes),
        ("inline_bytes", inline_bytes),
        ("repo_files_bytes", repo_files_bytes),
    ):
        if isinstance(val, bool) or not isinstance(val, int) or val < 0:
            raise SynthBudgetError(
                "invalid-budget", f"{name} must be a non-negative integer, got {val!r}"
            )
    if isinstance(read_factor, bool) or not isinstance(read_factor, (int, float)):
        raise SynthBudgetError(
            "invalid-budget", f"read_factor must be a number, got {read_factor!r}"
        )
    if not (0.0 <= float(read_factor) <= 1.0):
        raise SynthBudgetError(
            "invalid-budget",
            f"read_factor must be between 0.0 and 1.0, got {read_factor}",
        )
    effective_bytes = (
        prompt_bytes + inline_bytes + float(read_factor) * repo_files_bytes
    )
    return int(math.ceil(effective_bytes / 4.0))


def plan_participant_packet(
    budget: ParticipantBudget,
    *,
    stage: str = "generate",
    prompt_bytes: int = 0,
    inline_bytes: int = 0,
    repo_files_bytes: int = 0,
    read_factor: float = DEFAULT_READ_FACTOR,
    obligation_count: int = 1,
) -> PacketEstimate:
    """Estimate token fit and decide unit splitting per R-51, R-52, and R-56.

    - Keeps unsplit whenever the packet fits and either task_size != 'small' or
      obligation_count <= 12 (R-56).
    - Never splits 'synthesize', 'select-synthesis', or 'verify' (R-54).
    """
    if (
        isinstance(obligation_count, bool)
        or not isinstance(obligation_count, int)
        or obligation_count < 0
    ):
        raise SynthBudgetError(
            "invalid-budget",
            f"obligation_count must be a non-negative integer, got {obligation_count!r}",
        )
    est = estimate_packet_tokens(
        prompt_bytes=prompt_bytes,
        inline_bytes=inline_bytes,
        repo_files_bytes=repo_files_bytes,
        read_factor=read_factor,
    )
    effective_bytes = (
        prompt_bytes + inline_bytes + float(read_factor) * repo_files_bytes
    )
    usable = budget.usable_input_tokens
    fits = est <= usable

    if stage in ("synthesize", "select-synthesis", "verify"):
        return PacketEstimate(
            label=budget.label,
            stage=stage,
            prompt_bytes=prompt_bytes,
            inline_bytes=inline_bytes,
            repo_files_bytes=repo_files_bytes,
            read_factor=float(read_factor),
            effective_bytes=effective_bytes,
            estimated_tokens=est,
            usable_input_tokens=usable,
            fits=fits,
            should_split=False,
            split_reason=None,
            planned_units=1,
            obligation_count=obligation_count,
            estimate_label="heuristic",
        )

    should_split = False
    split_reason: Optional[str] = None
    if not fits:
        should_split = True
        split_reason = "packet-exceeds-budget"
    elif budget.task_size == "small" and obligation_count > SMALL_TASK_OBLIGATION_LIMIT:
        should_split = True
        split_reason = "small-task-obligation-limit"

    if not should_split:
        planned_units = 1
    else:
        by_tokens = int(math.ceil(est / usable)) if usable > 0 else 2
        by_obligations = (
            int(math.ceil(obligation_count / float(SMALL_TASK_OBLIGATION_LIMIT)))
            if budget.task_size == "small"
            and obligation_count > SMALL_TASK_OBLIGATION_LIMIT
            else 1
        )
        planned_units = max(2, by_tokens, by_obligations)

    return PacketEstimate(
        label=budget.label,
        stage=stage,
        prompt_bytes=prompt_bytes,
        inline_bytes=inline_bytes,
        repo_files_bytes=repo_files_bytes,
        read_factor=float(read_factor),
        effective_bytes=effective_bytes,
        estimated_tokens=est,
        usable_input_tokens=usable,
        fits=fits,
        should_split=should_split,
        split_reason=split_reason,
        planned_units=planned_units,
        obligation_count=obligation_count,
        estimate_label="heuristic",
    )


# ==================================================================================================
# 4. Cap bounds & exact dispatch arithmetic (37jip-mej96 Section 3.4, R-38, R-38a)
# ==================================================================================================


def validate_caps(
    *,
    refine_cap: int,
    synth_refine_cap: int,
    max_dispatches: int,
    retry_budget: int,
    concurrency: int,
) -> None:
    """Validate all run cap bounds fail-closed with exit 2."""
    try:
        _synth_config._check_int_range(
            "refine_cap",
            refine_cap,
            _synth_config.REFINE_CAP_BOUNDS,
            error_code="invalid-cap",
        )
        _synth_config._check_int_range(
            "synth_refine_cap",
            synth_refine_cap,
            _synth_config.SYNTH_REFINE_CAP_BOUNDS,
            error_code="invalid-cap",
        )
        _synth_config._check_int_range(
            "max_dispatches",
            max_dispatches,
            _synth_config.MAX_DISPATCHES_BOUNDS,
            error_code="invalid-cap",
        )
        _synth_config._check_int_range(
            "retry_budget",
            retry_budget,
            _synth_config.RETRY_BUDGET_BOUNDS,
            error_code="invalid-cap",
        )
        _synth_config._check_int_range(
            "concurrency",
            concurrency,
            _synth_config.CONCURRENCY_BOUNDS,
            error_code="invalid-cap",
        )
    except _synth_config.SynthConfigError as exc:
        raise SynthBudgetError(
            exc.code, exc.message, exit_code=exc.exit_code, detail=exc.detail
        ) from exc


def _validate_synthesizer_count(
    synthesizer_count: int,
    participant_count: int,
) -> int:
    """Validate synthesizer_count fail-closed with exit 2 'invalid-cap'."""
    if (
        isinstance(synthesizer_count, bool)
        or not isinstance(synthesizer_count, int)
        or synthesizer_count < 1
        or synthesizer_count > _synth_config.MAX_PARTICIPANTS
    ):
        raise SynthBudgetError(
            "invalid-cap",
            f"synthesizer_count must be an integer between 1 and "
            f"{_synth_config.MAX_PARTICIPANTS}, got {synthesizer_count!r}",
        )
    if synthesizer_count >= 2 and synthesizer_count > participant_count:
        raise SynthBudgetError(
            "invalid-cap",
            f"synthesizer_count ({synthesizer_count}) cannot exceed "
            f"participant_count ({participant_count})",
        )
    return synthesizer_count


def _compute_q_w_m(
    *,
    n: int,
    unit_counts: Sequence[int],
    split_flags: Sequence[bool],
    refine_cap: int,
    synth_refine_cap: int,
    retry_budget: int,
    verify: bool,
    research: bool,
    has_hidden_incumbent: bool,
    synthesizer_count: int = 1,
    selector_dispatch: bool = False,
) -> Tuple[bool, int, int, int]:
    synthesis = (n >= 2) or (n == 1 and has_hidden_incumbent)
    gen_units = sum(unit_counts)
    split_quality = sum(2 if is_split else 0 for is_split in split_flags)
    split_min = sum(1 if is_split else 0 for is_split in split_flags)
    cand_refine = (n * refine_cap * 2) if n >= 2 else 0
    if synthesis and synthesizer_count >= 2:
        synth_q = synthesizer_count + (1 if selector_dispatch else 0)
    else:
        synth_q = 1 if synthesis else 0
    synth_ref_q = 2 * synth_refine_cap
    synth_ref_m = 1 if synth_refine_cap > 0 else 0
    verify_q = 1 if verify else 0
    research_q = (2 if n >= 2 else 1) if research else 0

    q = (
        gen_units
        + split_quality
        + cand_refine
        + synth_q
        + synth_ref_q
        + verify_q
        + research_q
    )
    w = q * (1 + retry_budget)
    m = gen_units + split_min + synth_q + synth_ref_m + verify_q + research_q
    return synthesis, q, w, m


def compute_dispatch_plan(
    *,
    participant_count: int,
    mode: str = "thorough",
    kind: str = "spec",
    refine_cap: int,
    synth_refine_cap: int,
    max_dispatches: int,
    retry_budget: int,
    concurrency: int = 1,
    verify: Optional[bool] = None,
    has_hidden_incumbent: bool = False,
    unit_counts: Optional[Sequence[int]] = None,
    split_flags: Optional[Sequence[bool]] = None,
    synthesizer_count: int = 1,
    selector_dispatch: bool = False,
) -> DispatchPlan:
    """Compute exact Q, W, effective_ceiling, and M, enforcing R-38 and R-38a."""
    if (
        isinstance(participant_count, bool)
        or not isinstance(participant_count, int)
        or not (
            _synth_config.MIN_PARTICIPANTS
            <= participant_count
            <= _synth_config.MAX_PARTICIPANTS
        )
    ):
        raise SynthBudgetError(
            "invalid-cap",
            f"participant_count must be between {_synth_config.MIN_PARTICIPANTS} and "
            f"{_synth_config.MAX_PARTICIPANTS}, got {participant_count!r}",
        )
    if mode not in _synth_config.ALLOWED_MODES:
        raise SynthBudgetError(
            "invalid-cap",
            f"mode must be one of {list(_synth_config.ALLOWED_MODES)}, got {mode!r}",
        )
    if kind not in ("spec", "research"):
        raise SynthBudgetError(
            "invalid-cap", f"kind must be 'spec' or 'research', got {kind!r}"
        )

    eff_syn_count = _validate_synthesizer_count(synthesizer_count, participant_count)
    if not isinstance(selector_dispatch, bool):
        raise SynthBudgetError(
            "invalid-cap",
            f"selector_dispatch must be a boolean, got {type(selector_dispatch).__name__}",
        )

    validate_caps(
        refine_cap=refine_cap,
        synth_refine_cap=synth_refine_cap,
        max_dispatches=max_dispatches,
        retry_budget=retry_budget,
        concurrency=concurrency,
    )

    units = (
        tuple(int(u) for u in unit_counts)
        if unit_counts is not None
        else tuple(1 for _ in range(participant_count))
    )
    if len(units) != participant_count or any(u < 1 for u in units):
        raise SynthBudgetError(
            "invalid-cap",
            f"unit_counts must contain {participant_count} positive integers, got {list(units)!r}",
        )
    splits = (
        tuple(bool(s) for s in split_flags)
        if split_flags is not None
        else tuple(u > 1 for u in units)
    )
    if len(splits) != participant_count:
        raise SynthBudgetError(
            "invalid-cap",
            f"split_flags length ({len(splits)}) must match participant_count ({participant_count})",
        )

    eff_verify = (mode == "thorough") if verify is None else bool(verify)
    is_research = kind == "research"

    synthesis, q, w, m = _compute_q_w_m(
        n=participant_count,
        unit_counts=units,
        split_flags=splits,
        refine_cap=refine_cap,
        synth_refine_cap=synth_refine_cap,
        retry_budget=retry_budget,
        verify=eff_verify,
        research=is_research,
        has_hidden_incumbent=has_hidden_incumbent,
        synthesizer_count=eff_syn_count,
        selector_dispatch=selector_dispatch,
    )
    effective_ceiling = min(w, max_dispatches)

    if m > effective_ceiling:
        raise SynthBudgetError(
            "ceiling-below-minimum",
            f"minimum dispatches required ({m}) exceeds effective ceiling ({effective_ceiling}); "
            f"raise --max-dispatches to at least {m} or lower caps",
            detail={
                "minimum": m,
                "effective_ceiling": effective_ceiling,
                "Q": q,
                "W": w,
            },
        )

    warnings: List[str] = []
    thorough_w: Optional[int] = None
    if mode == "quick":
        thorough_defaults = _synth_config.BUILTIN_MODE_PROFILES["thorough"]
        _, _, thorough_w, _ = _compute_q_w_m(
            n=participant_count,
            unit_counts=units,
            split_flags=splits,
            refine_cap=int(thorough_defaults["refine_cap"]),
            synth_refine_cap=int(thorough_defaults["synth_refine_cap"]),
            retry_budget=int(thorough_defaults["retry_budget"]),
            verify=bool(thorough_defaults["verify"]),
            research=is_research,
            has_hidden_incumbent=has_hidden_incumbent,
            synthesizer_count=eff_syn_count,
            selector_dispatch=selector_dispatch,
        )
        if w >= thorough_w:
            warnings.append("quick-as-costly")

    eff_selector = selector_dispatch if (synthesis and eff_syn_count >= 2) else False

    return DispatchPlan(
        mode=mode,
        kind=kind,
        participant_count=participant_count,
        unit_counts=units,
        split_flags=splits,
        synthesis=synthesis,
        verify=eff_verify,
        research=is_research,
        refine_cap=refine_cap,
        synth_refine_cap=synth_refine_cap,
        retry_budget=retry_budget,
        max_dispatches=max_dispatches,
        concurrency=concurrency,
        quality_dispatches=q,
        worst_case_dispatches=w,
        effective_ceiling=effective_ceiling,
        minimum_dispatches=m,
        thorough_worst_case=thorough_w,
        warnings=tuple(warnings),
        synthesizer_count=eff_syn_count,
        selector_dispatch=eff_selector,
    )


# ==================================================================================================
# 5. NN capacity planning (37jip-mej96 Section 6.9, R-93)
# ==================================================================================================


def max_records_for_run(
    participant_count: int,
    *,
    has_hidden_incumbent: bool = False,
    synthesizer_count: int = 1,
) -> int:
    """Compute the R-93 / Section 6.9 upper bound on records a run can create.

    - N >= 2, K <= 1: 6 * N + 7
    - N >= 2, K >= 2: 6 * N + 7 + 3 * K + 3 (K alternative syntheses, selector assessment,
      and up to two synthesis redos under R-44)
    - N == 1 without incumbent: 3
    - N == 1 with incumbent: 10 (worst-case including regenerations)
    Never subtracts reused candidates: reused copies receive fresh id6s and NNs (R-25b).
    """
    if (
        isinstance(participant_count, bool)
        or not isinstance(participant_count, int)
        or not (
            _synth_config.MIN_PARTICIPANTS
            <= participant_count
            <= _synth_config.MAX_PARTICIPANTS
        )
    ):
        raise SynthBudgetError(
            "invalid-cap",
            f"participant_count must be between {_synth_config.MIN_PARTICIPANTS} and "
            f"{_synth_config.MAX_PARTICIPANTS}, got {participant_count!r}",
        )
    eff_syn_count = _validate_synthesizer_count(synthesizer_count, participant_count)
    if participant_count >= 2:
        base = 6 * participant_count + 7
        if eff_syn_count >= 2:
            return base + 3 * eff_syn_count + 3
        return base
    return 10 if has_hidden_incumbent else 3


def find_highest_existing_nn(repo_root: Path, set_id: str) -> Optional[int]:
    """Scan both research (excluding .data companions) and specs trees for highest NN in set_id."""
    repo = Path(repo_root)
    highest: Optional[int] = None

    research_root = _research_contract.resolve_research_root(repo)
    if research_root.is_dir():
        for path in research_root.rglob("*.md"):
            if _research_contract.companion_owner_stem(path, research_root) is not None:
                continue
            m = _artifact_naming.parse_clustered_prefix(path.name)
            if m is None or m.group("set") != set_id:
                continue
            nn = int(m.group("nn"))
            if highest is None or nn > highest:
                highest = nn

    specs_root = _record_placement.resolve_type_dir("specs", repo)
    if specs_root.is_dir():
        for path in specs_root.rglob("*.md"):
            m = _artifact_naming.parse_clustered_prefix(path.name)
            if m is None or m.group("set") != set_id:
                continue
            nn = int(m.group("nn"))
            if highest is None or nn > highest:
                highest = nn

    return highest


def check_nn_capacity(
    participant_count: int,
    *,
    set_id: str,
    highest_existing_nn: Optional[int] = None,
    repo_root: Optional[Path] = None,
    has_hidden_incumbent: bool = False,
    reused_candidates: int = 0,
    synthesizer_count: int = 1,
) -> NNPlan:
    """Enforce the two-digit Set order (NN <= 99) bound (R-93, AC-51).

    Reused candidates are NEVER subtracted from max_records because R-25b copies
    reused outputs into fresh records with new id6s and NNs (1-for-1 replacement).
    """
    max_records = max_records_for_run(
        participant_count,
        has_hidden_incumbent=has_hidden_incumbent,
        synthesizer_count=synthesizer_count,
    )
    existing = (
        highest_existing_nn
        if highest_existing_nn is not None
        else (
            find_highest_existing_nn(repo_root, set_id)
            if repo_root is not None
            else None
        )
    )

    if existing is None:
        if max_records > 100:
            raise SynthBudgetError(
                "nn-exhausted",
                f"Set {set_id!r} requires up to {max_records} records (exceeds 00..99 capacity)",
                detail={
                    "set_id": set_id,
                    "highest_existing_nn": None,
                    "max_records": max_records,
                },
            )
        return NNPlan(
            set_id=set_id,
            highest_existing_nn=None,
            max_records=max_records,
            start_nn=0,
            end_nn=max_records - 1,
            reused_candidates=reused_candidates,
        )

    end_nn = existing + max_records
    if end_nn > 99:
        raise SynthBudgetError(
            "nn-exhausted",
            f"Set {set_id!r} highest existing NN is {existing:02d} and this run may create "
            f"up to {max_records} records ({existing} + {max_records} = {end_nn} > 99); "
            "choose a new --set",
            detail={
                "set_id": set_id,
                "highest_existing_nn": existing,
                "max_records": max_records,
                "projected_end_nn": end_nn,
            },
        )
    return NNPlan(
        set_id=set_id,
        highest_existing_nn=existing,
        max_records=max_records,
        start_nn=existing + 1,
        end_nn=end_nn,
        reused_candidates=reused_candidates,
    )


# ==================================================================================================
# 6. Derived filename UTF-8 length guard (R-96a, AC-98)
# ==================================================================================================


def check_derived_filenames(
    *,
    date_str: str,
    set_id: str,
    slug: str,
    kind: str,
    participants: Sequence[Tuple[str, str]],
    has_hidden_incumbent: bool = False,
    max_bytes: int = MAX_FILENAME_BYTES,
) -> FilenameCheckResult:
    """Verify every derived filename is <= 240 UTF-8 bytes using worst-case 11-byte mnemonic IDs.

    Refuses with exit 2 `filename-too-long` naming a shorter `--slug` as the remedy;
    never truncates silently (R-96a).
    """
    if not slug or not isinstance(slug, str):
        raise SynthBudgetError("slug-missing", "slug must be a non-empty string")
    if kind not in ("spec", "research"):
        raise SynthBudgetError(
            "invalid-config", f"kind must be 'spec' or 'research', got {kind!r}"
        )

    id_placeholder = "a" * WORST_CASE_ID_BYTES
    prefix = f"{date_str}-{set_id}-99-{id_placeholder}-{slug}"
    synthesis = (len(participants) >= 2) or (
        len(participants) == 1 and has_hidden_incumbent
    )

    candidates: List[str] = [
        f"{prefix}-brief.research-prompt.md",
        f"{prefix}-brief.research-prompt.data",
    ]
    for ace, model_token in participants:
        candidates.append(f"{prefix}.{ace}.{model_token}.source-draft.md")
        candidates.append(f"{prefix}-review.{ace}.{model_token}.assessment.md")
        candidates.append(f"{prefix}-synth-review.{ace}.{model_token}.assessment.md")

    if synthesis:
        candidates.append(f"{prefix}-matrix.reconciliation.reconciliation-report.md")

    if kind == "spec":
        candidates.append(f"{prefix}.spec.md")
    else:
        if synthesis:
            candidates.append(f"{prefix}.reconciliation.findings.md")
        else:
            for ace, model_token in participants:
                candidates.append(f"{prefix}.{ace}.{model_token}.findings.md")

    longest_name = ""
    longest_len = -1
    for name in candidates:
        byte_len = len(name.encode("utf-8"))
        if byte_len > longest_len:
            longest_len = byte_len
            longest_name = name

    if longest_len > max_bytes:
        raise SynthBudgetError(
            "filename-too-long",
            f"derived filename {longest_name!r} is {longest_len} UTF-8 bytes "
            f"(limit {max_bytes}); pass a shorter --slug (never truncated silently)",
            detail={
                "filename": longest_name,
                "byte_length": longest_len,
                "limit_bytes": max_bytes,
            },
        )

    return FilenameCheckResult(
        checked_count=len(candidates),
        longest_filename=longest_name,
        max_byte_length=longest_len,
        limit_bytes=max_bytes,
    )


# ==================================================================================================
# 7. Stage-gate preview planning (R-120, R-122, AC-102)
# ==================================================================================================


def plan_stage_gates(
    *,
    gates: str,
    participant_labels: Sequence[str],
    kind: str = "spec",
    has_hidden_incumbent: bool = False,
) -> Tuple[GateCheckpoint, ...]:
    """Compute exact planned stage-gate pauses and awaited document slots before --apply."""
    if gates not in _synth_config.ALLOWED_GATES:
        raise SynthBudgetError(
            "invalid-config",
            f"gates must be one of {list(_synth_config.ALLOWED_GATES)}, got {gates!r}",
        )
    if kind not in ("spec", "research"):
        raise SynthBudgetError(
            "invalid-config", f"kind must be 'spec' or 'research', got {kind!r}"
        )
    if gates == "exceptions":
        return ()

    n = len(participant_labels)
    synthesis = (n >= 2) or (n == 1 and has_hidden_incumbent)
    working_slot = "working-spec" if kind == "spec" else "working-findings"

    if synthesis:
        cand_slots = tuple(f"candidate:{lbl}" for lbl in participant_labels)
        return (
            GateCheckpoint(
                name="before-synthesize",
                stage_before="synthesize",
                awaited_slots=cand_slots,
                description=(
                    f"stage-gate before synthesize waiting on {n} candidate(s): "
                    f"{', '.join(cand_slots)}"
                ),
            ),
            GateCheckpoint(
                name="before-finalize",
                stage_before="finalize",
                awaited_slots=(working_slot,),
                description=(
                    f"stage-gate before finalize waiting on working document: {working_slot}"
                ),
            ),
        )

    return (
        GateCheckpoint(
            name="before-finalize",
            stage_before="finalize",
            awaited_slots=(working_slot,),
            description=(
                f"stage-gate before finalize waiting on working document: {working_slot}"
            ),
        ),
    )


# ==================================================================================================
# Integrated planning & pure preview renderer (R-02, AC-2, AC-66)
# ==================================================================================================


def build_synth_plan(
    resolved_config: _synth_config.ResolvedSynthConfig,
    *,
    set_id: str,
    slug: str,
    date_str: str,
    repo_root: Optional[Path] = None,
    highest_existing_nn: Optional[int] = None,
    budget_flags: Optional[Sequence[str]] = None,
    prompt_bytes: int = 0,
    inline_bytes: int = 0,
    repo_files_bytes: int = 0,
    read_factor: float = DEFAULT_READ_FACTOR,
    obligation_count: int = 1,
    reused_candidates: int = 0,
    opencode_limits_probe: Optional[Callable[[str], DiscoveredLimits]] = None,
    subprocess_runner: Optional[Callable[..., Any]] = None,
) -> SynthExecutionPlan:
    """Build a complete, side-effect-free pre-apply SynthExecutionPlan."""
    labels = [p.label for p in resolved_config.participants]
    parsed_budget_flags = parse_budget_flags(budget_flags, labels)

    limits_cache: Dict[Tuple[str, str], DiscoveredLimits] = {}
    budgets: Dict[str, ParticipantBudget] = {}
    packets: Dict[str, PacketEstimate] = {}
    unit_counts: List[int] = []
    split_flags: List[bool] = []

    for p in resolved_config.participants:
        key = (p.runner, p.model_id)
        if key not in limits_cache:
            limits_cache[key] = discover_participant_limits(
                p.runner,
                p.model_id,
                opencode_limits_probe=opencode_limits_probe,
                subprocess_runner=subprocess_runner,
            )
        budget = resolve_participant_budget(
            p,
            flag_overrides=parsed_budget_flags.get(p.label),
            discovered=limits_cache[key],
        )
        pkt = plan_participant_packet(
            budget,
            stage="generate",
            prompt_bytes=prompt_bytes,
            inline_bytes=inline_bytes,
            repo_files_bytes=repo_files_bytes,
            read_factor=read_factor,
            obligation_count=obligation_count,
        )
        budgets[p.label] = budget
        packets[p.label] = pkt
        unit_counts.append(pkt.planned_units)
        split_flags.append(pkt.should_split)

    syn_count = (
        len(resolved_config.synthesizers)
        if len(resolved_config.synthesizers) >= 2
        else 1
    )
    selector_dispatch = (
        len(resolved_config.synthesizers) >= 2
        and resolved_config.roles.select is not None
    )

    dispatches = compute_dispatch_plan(
        participant_count=len(resolved_config.participants),
        mode=resolved_config.mode,
        kind=resolved_config.kind,
        refine_cap=resolved_config.refine_cap,
        synth_refine_cap=resolved_config.synth_refine_cap,
        max_dispatches=resolved_config.max_dispatches,
        retry_budget=resolved_config.retry_budget,
        concurrency=resolved_config.concurrency,
        verify=resolved_config.verify,
        has_hidden_incumbent=resolved_config.has_hidden_incumbent,
        unit_counts=unit_counts,
        split_flags=split_flags,
        synthesizer_count=syn_count,
        selector_dispatch=selector_dispatch,
    )

    nn_plan = check_nn_capacity(
        len(resolved_config.participants),
        set_id=set_id,
        highest_existing_nn=highest_existing_nn,
        repo_root=repo_root,
        has_hidden_incumbent=resolved_config.has_hidden_incumbent,
        reused_candidates=reused_candidates,
        synthesizer_count=syn_count,
    )

    fn_check = check_derived_filenames(
        date_str=date_str,
        set_id=set_id,
        slug=slug,
        kind=resolved_config.kind,
        participants=[(p.ace, p.model_token) for p in resolved_config.participants],
        has_hidden_incumbent=resolved_config.has_hidden_incumbent,
    )

    gates = plan_stage_gates(
        gates=resolved_config.gates,
        participant_labels=labels,
        kind=resolved_config.kind,
        has_hidden_incumbent=resolved_config.has_hidden_incumbent,
    )

    all_warnings: List[str] = list(resolved_config.warnings)
    for w in dispatches.warnings:
        if w not in all_warnings:
            all_warnings.append(w)

    return SynthExecutionPlan(
        config=resolved_config,
        set_id=set_id,
        slug=slug,
        date_str=date_str,
        budgets=budgets,
        packets=packets,
        dispatches=dispatches,
        nn_plan=nn_plan,
        filename_check=fn_check,
        gates=gates,
        warnings=tuple(all_warnings),
    )


def format_plan_preview(plan: SynthExecutionPlan) -> str:
    """Render a deterministic, accessible human preview of SynthExecutionPlan (writes nothing)."""
    cfg = plan.config
    d = plan.dispatches
    lines: List[str] = [
        f"! PREVIEW  synth {cfg.kind} run (not started)",
        f"  Set         {plan.set_id}  slug {plan.slug}  date {plan.date_str}",
        f"  Mode        {cfg.mode} (assurance: {cfg.mode})  gates {cfg.gates}",
        f"  Providers   {', '.join(cfg.providers)}",
        f"  Diversity   model-diversity: {cfg.model_diversity}",
    ]
    if len(cfg.synthesizers) >= 2:
        selector_display = (
            f"{cfg.roles.select} (blind selector)"
            if cfg.roles.select is not None
            else "human (aw synth decide)"
        )
        lines.append(
            f"  Synthesizers {', '.join(cfg.synthesizers)}  selector {selector_display}"
        )
    lines.append("  Roster:")
    for p in cfg.participants:
        cap = p.capability
        b = plan.budgets[p.label]
        pkt = plan.packets[p.label]
        variant_str = (
            f"variant {p.launch.variant}" if p.launch.variant else "variant default"
        )
        lines.append(
            f"    {p.label}  {p.runner}  {p.profile}  {variant_str}  "
            f"provider {cap.provider}  {cap.verdict}  "
            f"isolation {cap.isolation}  "
            f"out-of-worktree {cap.out_of_worktree_access}  "
            f"write-confinement: {cap.write_confinement}  "
            f"network: {cap.network}"
        )
        lines.append(
            f"      budget {b.format_limits_display()}  "
            f"reserve_fraction {b.reserve_fraction:g} ({b.sources['reserve_fraction']})  "
            f"task_size {b.task_size} ({b.sources['task_size']})  "
            f"packet {pkt.estimated_tokens} tokens ({pkt.estimate_label}, "
            f"units={pkt.planned_units}, fits={pkt.fits})"
        )
    lines.append(
        f"  Dispatches  Q={d.quality_dispatches}, W={d.worst_case_dispatches} "
        f"(retry budget {d.retry_budget}), ceiling {d.effective_ceiling} "
        f"(--max-dispatches {d.max_dispatches}), M={d.minimum_dispatches}"
    )
    lines.append(
        f"  Records     up to {plan.nn_plan.max_records} in set {plan.set_id} "
        f"(NN {plan.nn_plan.start_nn:02d}..{plan.nn_plan.end_nn:02d})"
    )
    lines.append(
        f"  Gates       {len(plan.gates)} stage-gate pause(s)"
        + (
            ": "
            + "; ".join(f"{g.name} ({', '.join(g.awaited_slots)})" for g in plan.gates)
            if plan.gates
            else " (exceptions only)"
        )
    )
    if plan.warnings:
        lines.append(f"  Warnings    {', '.join(plan.warnings)}")
    return "\n".join(lines) + "\n"
