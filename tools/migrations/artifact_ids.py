"""Opt-in artifact ID issuance enablement preflight, apply, and pause flow.

Implements spec 76yeh-wib20 R6.1-R6.4 and AC-6:
- Preview-only by default with a deterministic state-bound ``--preview-token``.
- Fail-closed prerequisite checks before enabling ``artifact_ids.issuance_mode = "id10"``.
- Explicit ``--apply --preview-token <digest>`` guarded by ``artifact_core.artifact_allocation_lock``
  and atomic ``.aw/config/project.json`` writes preserving all other keys and key order.
- Safe ``--pause`` reverting future mints to ``"id6"`` while preserving dual-format reads of
  already-issued ``MNCuVCu-CuVCuMN`` artifacts and active mnemonic ``<setid>`` enforcement.
- Strictly outside ``chain.MIGRATIONS`` and ``CURRENT_METADATA_SCHEMA`` so bare ``aw migrate``
  never silently enables ``id10`` issuance.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import hmac
import json
import os
from pathlib import Path
import stat
import tempfile
from typing import Any, Dict, List, Optional, Tuple, Union

from agent_workflows import (
    agent_schema,
    artifact_core,
    artifact_naming,
    config,
    engine,
    project_context,
    project_schema,
)
from agent_workflows.migrations import chain
from tools.migrations import m0001_discover, m0001_preflight

SAMPLE_ID10 = "43bim-tox82"
SAMPLE_ID10_FILENAME = "20261204-gamma-01-43bim-tox82-x.ipd.md"
ZERO_REWRITE_NOTICE = (
    "Zero legacy records or append-only history logs will be rewritten."
)
_ABSENT_SHA256 = "<absent>"


@dataclass(frozen=True)
class PreflightCondition:
    """Outcome of one opt-in enablement or pause prerequisite check."""

    name: str
    passed: bool
    detail: str
    remedy: str = ""

    def to_dict(self) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "name": self.name,
            "passed": self.passed,
            "detail": self.detail,
        }
        if self.remedy:
            payload["remedy"] = self.remedy
        return payload


@dataclass(frozen=True)
class ArtifactIdsReport:
    """Structured result of ``aw migrate artifact-ids`` (preview, apply, or pause)."""

    action: str
    ok: bool
    exit_code: int
    status: str
    applied: bool
    changed: bool
    idempotent_noop: bool
    previous_effective_mode: str
    effective_issuance_mode: str
    raw_issuance_mode: Any
    raw_issuance_mode_present: bool
    raw_issuance_mode_malformed: bool
    target_issuance_mode: str
    project_json_rel: str
    project_json_path: Path
    project_json_sha256: str
    metadata_schema: Optional[int]
    pending_migrations: Tuple[str, ...]
    layout_state: str
    reader_ready: bool
    preview_token: Optional[str]
    stale_token: bool
    zero_rewrite_notice: str
    conditions: Tuple[PreflightCondition, ...]
    warnings: Tuple[str, ...]
    summary: str
    next_command: str

    def failed_conditions(self) -> Tuple[PreflightCondition, ...]:
        """Return only prerequisite conditions that failed."""
        return tuple(c for c in self.conditions if not c.passed)

    def to_data_dict(self) -> Dict[str, Any]:
        """Return a JSON-serializable dictionary with no absolute paths."""
        return {
            "action": self.action,
            "ok": self.ok,
            "applied": self.applied,
            "changed": self.changed,
            "idempotent_noop": self.idempotent_noop,
            "previous_effective_mode": self.previous_effective_mode,
            "effective_issuance_mode": self.effective_issuance_mode,
            "raw_issuance_mode": (
                self.raw_issuance_mode
                if isinstance(
                    self.raw_issuance_mode, (str, int, float, bool, list, dict)
                )
                or self.raw_issuance_mode is None
                else repr(self.raw_issuance_mode)
            ),
            "raw_issuance_mode_present": self.raw_issuance_mode_present,
            "raw_issuance_mode_malformed": self.raw_issuance_mode_malformed,
            "target_issuance_mode": self.target_issuance_mode,
            "project_json": self.project_json_rel,
            "project_json_sha256": self.project_json_sha256,
            "metadata_schema": self.metadata_schema,
            "pending_migrations": list(self.pending_migrations),
            "layout_state": self.layout_state,
            "reader_ready": self.reader_ready,
            "preview_token": self.preview_token,
            "stale_token": self.stale_token,
            "zero_rewrite_notice": self.zero_rewrite_notice,
            "conditions": [c.to_dict() for c in self.conditions],
            "warnings": list(self.warnings),
        }


def _relative_display_path(path: Path, repo_path: Path) -> str:
    """Return a repository-relative POSIX display path, never an absolute user path."""
    try:
        return path.resolve().relative_to(repo_path.resolve()).as_posix()
    except (OSError, ValueError):
        return agent_schema.redact_home_paths(path.name or ".aw/config/project.json")


def _sanitize_text(text: str, repo_path: Path, project_json: Path) -> str:
    """Replace absolute repository, config, and home paths with relative placeholders."""
    rel_cfg = _relative_display_path(project_json, repo_path)
    cleaned = text
    for raw_target, replacement in (
        (str(project_json), rel_cfg),
        (str(project_json.resolve()), rel_cfg),
        (str(repo_path), "<repo>"),
        (str(repo_path.resolve()), "<repo>"),
    ):
        if raw_target:
            cleaned = cleaned.replace(raw_target, replacement)
    return agent_schema.redact_home_paths(cleaned)


def check_reader_readiness() -> Tuple[bool, str]:
    """Behaviorally verify dual-format reader, filename parser, and allocator readiness."""
    problems: List[str] = []

    try:
        id_valid = bool(artifact_core.is_valid_artifact_id(SAMPLE_ID10))
    except Exception as exc:
        id_valid = False
        problems.append(
            f"artifact_core.is_valid_artifact_id({SAMPLE_ID10!r}) raised {type(exc).__name__}: {exc}"
        )
    else:
        if not id_valid:
            problems.append(
                f"artifact_core.is_valid_artifact_id({SAMPLE_ID10!r}) returned False"
            )

    try:
        parts = artifact_naming.identity_parts(SAMPLE_ID10_FILENAME)
    except Exception as exc:
        parts = None
        problems.append(
            f"artifact_naming.identity_parts({SAMPLE_ID10_FILENAME!r}) raised {type(exc).__name__}: {exc}"
        )
    else:
        if not (
            isinstance(parts, tuple) and len(parts) == 4 and parts[3] == SAMPLE_ID10
        ):
            problems.append(
                f"artifact_naming.identity_parts({SAMPLE_ID10_FILENAME!r}) returned {parts!r}, expected id {SAMPLE_ID10!r}"
            )

    if not callable(getattr(artifact_core, "allocate_and_create", None)):
        problems.append("artifact_core.allocate_and_create is missing or not callable")

    if not callable(getattr(artifact_naming, "validate_mnemonic_set_id", None)):
        problems.append(
            "artifact_naming.validate_mnemonic_set_id is missing or not callable"
        )

    if problems:
        return False, "; ".join(problems)
    return (
        True,
        "Dual-format validator, clustered filename parser, allocator, and mnemonic setid validator passed behavioral checks.",
    )


def _check_config_state(
    repo_path: Path,
    project_json: Path,
    project_json_rel: str,
) -> Tuple[
    PreflightCondition,
    Optional[Dict[str, Any]],
    str,
    bool,
]:
    """Inspect ``project.json`` readability, JSON-object validity, and writability.

    Returns ``(condition, parsed_dict_or_none, sha256_or_absent, file_existed)``.
    """
    if project_json.exists():
        if project_json.is_dir():
            return (
                PreflightCondition(
                    name="CONFIG",
                    passed=False,
                    detail=f"{project_json_rel} is a directory, not a JSON file.",
                    remedy=f"Replace {project_json_rel} with a valid JSON object file.",
                ),
                None,
                "<directory>",
                True,
            )
        try:
            raw_bytes = project_json.read_bytes()
        except OSError as exc:
            return (
                PreflightCondition(
                    name="CONFIG",
                    passed=False,
                    detail=f"{project_json_rel} is not readable ({type(exc).__name__}: {exc}).",
                    remedy=f"Make {project_json_rel} readable and writable before retrying.",
                ),
                None,
                "<unreadable>",
                True,
            )
        sha256_hex = hashlib.sha256(raw_bytes).hexdigest()
        try:
            parsed = json.loads(raw_bytes.decode("utf-8"))
        except (UnicodeDecodeError, ValueError) as exc:
            return (
                PreflightCondition(
                    name="CONFIG",
                    passed=False,
                    detail=f"{project_json_rel} is not valid UTF-8 JSON ({exc}).",
                    remedy=f"Fix the JSON syntax in {project_json_rel} before retrying.",
                ),
                None,
                sha256_hex,
                True,
            )
        if not isinstance(parsed, dict):
            return (
                PreflightCondition(
                    name="CONFIG",
                    passed=False,
                    detail=(
                        f"{project_json_rel} must contain a JSON object, "
                        f"got {type(parsed).__name__}."
                    ),
                    remedy=f"Replace {project_json_rel} with a JSON object before retrying.",
                ),
                None,
                sha256_hex,
                True,
            )
        file_writable = os.access(project_json, os.W_OK)
        parent_writable = os.access(project_json.parent, os.W_OK)
        if not file_writable or not parent_writable:
            which = (
                project_json_rel
                if not file_writable
                else _relative_display_path(project_json.parent, repo_path)
            )
            return (
                PreflightCondition(
                    name="CONFIG",
                    passed=False,
                    detail=f"{which} is not writable.",
                    remedy=f"Grant write permission on {project_json_rel} and its parent directory.",
                ),
                parsed,
                sha256_hex,
                True,
            )
        return (
            PreflightCondition(
                name="CONFIG",
                passed=True,
                detail=f"{project_json_rel} is readable, a JSON object, and writable.",
            ),
            parsed,
            sha256_hex,
            True,
        )

    # Missing file counts as an empty object and is created on apply if its parent path is writable.
    parent = project_json.parent
    probe_dir = parent
    while not probe_dir.exists() and probe_dir != probe_dir.parent:
        probe_dir = probe_dir.parent
    if parent.exists() and not parent.is_dir():
        return (
            PreflightCondition(
                name="CONFIG",
                passed=False,
                detail=f"Parent path for {project_json_rel} exists and is not a directory.",
                remedy=f"Remove or rename the non-directory blocking {project_json_rel}.",
            ),
            None,
            _ABSENT_SHA256,
            False,
        )
    if not probe_dir.is_dir() or not os.access(probe_dir, os.W_OK):
        return (
            PreflightCondition(
                name="CONFIG",
                passed=False,
                detail=f"Parent directory for {project_json_rel} is not writable.",
                remedy=f"Grant write permission so {project_json_rel} can be created.",
            ),
            None,
            _ABSENT_SHA256,
            False,
        )
    return (
        PreflightCondition(
            name="CONFIG",
            passed=True,
            detail=(
                f"{project_json_rel} is absent (treated as an empty JSON object "
                "and created on apply); parent directory is writable."
            ),
        ),
        {},
        _ABSENT_SHA256,
        False,
    )


def _inspect_issuance_mode(
    repo_path: Path,
    project_json: Path,
    parsed_config: Optional[Dict[str, Any]],
) -> Tuple[str, Any, bool, bool, List[str]]:
    """Read issuance mode strictly through Order 13 config helpers.

    Returns ``(effective_mode, raw_value, raw_present, raw_malformed, warnings)``.
    """
    raw_warnings: List[str] = []
    effective_mode = config.get_artifact_id_issuance_mode(
        repo_path, warn=raw_warnings.append
    )
    sanitized_warnings = [
        _sanitize_text(w, repo_path, project_json) for w in raw_warnings
    ]

    if parsed_config is None or config.ARTIFACT_IDS_POLICY_KEY not in parsed_config:
        return effective_mode, None, False, bool(sanitized_warnings), sanitized_warnings

    section = parsed_config.get(config.ARTIFACT_IDS_POLICY_KEY)
    if section is None:
        return effective_mode, None, False, False, sanitized_warnings
    if not isinstance(section, dict):
        return effective_mode, section, True, True, sanitized_warnings
    if "issuance_mode" not in section:
        return effective_mode, None, False, False, sanitized_warnings

    raw_mode = section.get("issuance_mode")
    if raw_mode is None:
        return effective_mode, None, False, False, sanitized_warnings

    valid = isinstance(raw_mode, str) and raw_mode in config.ARTIFACT_ID_ISSUANCE_MODES
    return effective_mode, raw_mode, True, (not valid), sanitized_warnings


def _check_layout_condition(repo_path: Path) -> Tuple[PreflightCondition, str]:
    """Check prerequisite (2): no pending legacy .agents/ layout or split-brain state."""
    records_root = project_context.project_records_dir(repo_path)
    layout_needed, layout_reason = m0001_discover._compute_layout_stage_needed(
        repo_path, records_root
    )
    split_brain = engine.detect_split_brain_layout(repo_path)
    if layout_needed or split_brain:
        reasons: List[str] = []
        if layout_needed:
            reasons.append(layout_reason)
        if split_brain:
            reasons.append("split-brain .agents/workflows layout detected")
        joined = "; ".join(reasons)
        state = f"pending:{joined}"
        return (
            PreflightCondition(
                name="LAYOUT",
                passed=False,
                detail=f"Pending legacy .agents/ layout detected ({joined}).",
                remedy="Complete layout migration with 'aw migrate layout' or 'aw migrate' first.",
            ),
            state,
        )
    return (
        PreflightCondition(
            name="LAYOUT",
            passed=True,
            detail=f"Repository layout is clean ({layout_reason}).",
        ),
        "clean",
    )


def _check_metadata_schema_condition(
    repo_path: Path,
    project_json: Path,
) -> Tuple[PreflightCondition, Optional[int], Tuple[str, ...]]:
    """Check prerequisite (3): metadata_schema >= CURRENT_METADATA_SCHEMA and no pending m0001."""
    try:
        schema_val = chain.read_metadata_schema(repo_path)
    except (OSError, ValueError) as exc:
        return (
            PreflightCondition(
                name="METADATA_SCHEMA",
                passed=False,
                detail=(
                    "Unable to read metadata_schema: "
                    f"{_sanitize_text(str(exc), repo_path, project_json)}."
                ),
                remedy="Fix .aw/config/project.json and run 'aw migrate metadata' first.",
            ),
            None,
            (),
        )

    try:
        pending = chain.pending_migrations(repo_path)
    except (OSError, ValueError) as exc:
        return (
            PreflightCondition(
                name="METADATA_SCHEMA",
                passed=False,
                detail=(
                    "Unable to evaluate pending metadata migrations: "
                    f"{_sanitize_text(str(exc), repo_path, project_json)}."
                ),
                remedy="Fix .aw/config/project.json and run 'aw migrate metadata' first.",
            ),
            schema_val,
            (),
        )

    pending_names = tuple(f"{m.number:04d}-{m.name}" for m in pending)
    current = chain.CURRENT_METADATA_SCHEMA
    if schema_val is None or schema_val < current or pending_names:
        parts: List[str] = []
        if schema_val is None:
            parts.append(f"metadata_schema is unset (requires >= {current})")
        elif schema_val < current:
            parts.append(f"metadata_schema is {schema_val} (requires >= {current})")
        if pending_names:
            parts.append(f"pending migrations: {', '.join(pending_names)}")
        return (
            PreflightCondition(
                name="METADATA_SCHEMA",
                passed=False,
                detail="; ".join(parts) + ".",
                remedy="Run 'aw migrate metadata' (or 'aw migrate') before enabling id10 issuance.",
            ),
            schema_val,
            pending_names,
        )

    return (
        PreflightCondition(
            name="METADATA_SCHEMA",
            passed=True,
            detail=f"metadata_schema is {schema_val} (current {current}) with no pending migrations.",
        ),
        schema_val,
        pending_names,
    )


def _check_worktree_and_lock_conditions(
    repo_path: Path,
    project_json: Path,
) -> Tuple[PreflightCondition, PreflightCondition]:
    """Check prerequisite (5): reuse m0001_preflight worktree and integration-lock helpers."""
    wt_failures: List[str] = []
    wt_overridden: List[Dict[str, str]] = []
    wt_warnings: List[str] = []
    m0001_preflight._check_worktree(
        repo_path,
        force_worktree=False,
        failures=wt_failures,
        overridden=wt_overridden,
        warnings=wt_warnings,
    )
    if wt_failures:
        raw_wt = wt_failures[0]
        if raw_wt.startswith("WORKTREE:"):
            raw_wt = raw_wt[len("WORKTREE:") :].strip()
        if "; pass --force-worktree" in raw_wt:
            raw_wt = raw_wt.split("; pass --force-worktree", 1)[0].strip()
        wt_cond = PreflightCondition(
            name="WORKTREE",
            passed=False,
            detail=_sanitize_text(raw_wt, repo_path, project_json),
            remedy="Run 'aw migrate artifact-ids' from the repository's main checkout, not a linked worktree.",
        )
    else:
        wt_cond = PreflightCondition(
            name="WORKTREE",
            passed=True,
            detail="Running in the repository's main checkout.",
        )

    lock_failures: List[str] = []
    lock_overridden: List[Dict[str, str]] = []
    lock_warnings: List[str] = []
    m0001_preflight._check_integration_lock(
        repo_path,
        force=False,
        failures=lock_failures,
        overridden=lock_overridden,
        warnings=lock_warnings,
    )
    if lock_failures:
        raw_lock = lock_failures[0]
        if raw_lock.startswith("LOCK:"):
            raw_lock = raw_lock[len("LOCK:") :].strip()
        if "; wait for the active run" in raw_lock:
            raw_lock = raw_lock.split("; wait for the active run", 1)[0].strip()
        lock_cond = PreflightCondition(
            name="LOCK",
            passed=False,
            detail=_sanitize_text(raw_lock, repo_path, project_json),
            remedy="Wait for the active publish holding integration.lock to finish and retry.",
        )
    else:
        lock_cond = PreflightCondition(
            name="LOCK",
            passed=True,
            detail="Repository integration lock is free.",
        )

    return wt_cond, lock_cond


def compute_preview_token(
    *,
    metadata_schema: Optional[int],
    pending_migrations: Tuple[str, ...],
    raw_issuance_mode_present: bool,
    raw_issuance_mode_malformed: bool,
    raw_issuance_mode: Any,
    effective_issuance_mode: str,
    project_json_sha256: str,
    layout_state: str,
    reader_ready: bool,
) -> str:
    """Compute a deterministic SHA-256 preview token over all enablement preflight inputs."""
    token_payload = {
        "v": 1,
        "metadata_schema": metadata_schema,
        "pending_migrations": list(pending_migrations),
        "raw_issuance_mode_present": raw_issuance_mode_present,
        "raw_issuance_mode_malformed": raw_issuance_mode_malformed,
        "raw_issuance_mode": raw_issuance_mode,
        "effective_issuance_mode": effective_issuance_mode,
        "project_json_sha256": project_json_sha256,
        "layout_state": layout_state,
        "reader_ready": reader_ready,
    }
    encoded = json.dumps(
        token_payload,
        sort_keys=True,
        separators=(",", ":"),
        default=repr,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _write_issuance_mode_atomic(
    project_json: Path,
    existing_data: Dict[str, Any],
    *,
    file_existed: bool,
    target_mode: str,
) -> str:
    """Atomically write ``artifact_ids.issuance_mode = target_mode`` preserving other keys/order."""
    if target_mode not in config.ARTIFACT_ID_ISSUANCE_MODES:
        raise ValueError(
            f"Invalid target issuance mode {target_mode!r}; expected one of "
            f"{config.ARTIFACT_ID_ISSUANCE_MODES!r}"
        )

    if file_existed:
        data: Dict[str, Any] = dict(existing_data)
    else:
        default_schema_version = getattr(
            project_schema,
            "SCHEMA_VERSION",
            project_schema.ProjectPolicySchema().schema_version,
        )
        data = {"schema_version": default_schema_version}

    existing_section = data.get(config.ARTIFACT_IDS_POLICY_KEY)
    if isinstance(existing_section, dict):
        updated_section: Dict[str, Any] = dict(existing_section)
        updated_section["issuance_mode"] = target_mode
    else:
        updated_section = {"issuance_mode": target_mode}
    data[config.ARTIFACT_IDS_POLICY_KEY] = updated_section

    payload = json.dumps(data, indent=2) + "\n"
    project_json.parent.mkdir(parents=True, exist_ok=True)

    existing_mode_bits: Optional[int] = None
    if file_existed:
        try:
            existing_mode_bits = stat.S_IMODE(project_json.stat().st_mode)
        except OSError:
            existing_mode_bits = None

    fd, tmp_name = tempfile.mkstemp(
        dir=str(project_json.parent),
        prefix=f".tmp_{project_json.name}_",
        suffix=".tmp",
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        if existing_mode_bits is not None:
            try:
                os.chmod(tmp_path, existing_mode_bits)
            except OSError:
                pass
        os.replace(tmp_path, project_json)
    except Exception:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
        raise

    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _evaluate_full_preflight(
    repo_path: Path,
) -> Tuple[
    Path,
    str,
    Optional[Dict[str, Any]],
    str,
    bool,
    str,
    Any,
    bool,
    bool,
    List[str],
    Optional[int],
    Tuple[str, ...],
    str,
    bool,
    Tuple[PreflightCondition, ...],
    str,
]:
    """Evaluate all five prerequisites for preview and ``--apply`` without mutating disk."""
    project_json = chain._resolve_project_json(repo_path)
    project_json_rel = _relative_display_path(project_json, repo_path)

    reader_ok, reader_detail = check_reader_readiness()
    reader_cond = PreflightCondition(
        name="READER_READINESS",
        passed=reader_ok,
        detail=reader_detail,
        remedy=(
            ""
            if reader_ok
            else "Upgrade agent-workflows to a dual-format build supporting MNCuVCu-CuVCuMN IDs."
        ),
    )
    layout_cond, layout_state = _check_layout_condition(repo_path)
    schema_cond, schema_val, pending_names = _check_metadata_schema_condition(
        repo_path, project_json
    )
    config_cond, parsed_cfg, cfg_sha256, file_existed = _check_config_state(
        repo_path, project_json, project_json_rel
    )
    wt_cond, lock_cond = _check_worktree_and_lock_conditions(repo_path, project_json)

    effective_mode, raw_mode, raw_present, raw_malformed, mode_warnings = (
        _inspect_issuance_mode(repo_path, project_json, parsed_cfg)
    )

    token = compute_preview_token(
        metadata_schema=schema_val,
        pending_migrations=pending_names,
        raw_issuance_mode_present=raw_present,
        raw_issuance_mode_malformed=raw_malformed,
        raw_issuance_mode=raw_mode,
        effective_issuance_mode=effective_mode,
        project_json_sha256=cfg_sha256,
        layout_state=layout_state,
        reader_ready=reader_ok,
    )

    conditions = (
        reader_cond,
        layout_cond,
        schema_cond,
        config_cond,
        wt_cond,
        lock_cond,
    )
    return (
        project_json,
        project_json_rel,
        parsed_cfg,
        cfg_sha256,
        file_existed,
        effective_mode,
        raw_mode,
        raw_present,
        raw_malformed,
        mode_warnings,
        schema_val,
        pending_names,
        layout_state,
        reader_ok,
        conditions,
        token,
    )


def preview(repo: Union[str, Path]) -> ArtifactIdsReport:
    """Run read-only preflight and compute the state-bound ``--preview-token``."""
    repo_path = Path(repo)
    (
        project_json,
        project_json_rel,
        _parsed_cfg,
        cfg_sha256,
        _file_existed,
        effective_mode,
        raw_mode,
        raw_present,
        raw_malformed,
        mode_warnings,
        schema_val,
        pending_names,
        layout_state,
        reader_ok,
        conditions,
        token,
    ) = _evaluate_full_preflight(repo_path)

    failed = tuple(c for c in conditions if not c.passed)
    if failed:
        names = ", ".join(c.name for c in failed)
        return ArtifactIdsReport(
            action="preview",
            ok=False,
            exit_code=1,
            status="fail",
            applied=False,
            changed=False,
            idempotent_noop=False,
            previous_effective_mode=effective_mode,
            effective_issuance_mode=effective_mode,
            raw_issuance_mode=raw_mode,
            raw_issuance_mode_present=raw_present,
            raw_issuance_mode_malformed=raw_malformed,
            target_issuance_mode="id10",
            project_json_rel=project_json_rel,
            project_json_path=project_json,
            project_json_sha256=cfg_sha256,
            metadata_schema=schema_val,
            pending_migrations=pending_names,
            layout_state=layout_state,
            reader_ready=reader_ok,
            preview_token=token,
            stale_token=False,
            zero_rewrite_notice=ZERO_REWRITE_NOTICE,
            conditions=conditions,
            warnings=tuple(mode_warnings),
            summary=(
                f"Preflight refused id10 enablement ({len(failed)} failed check(s): {names}). "
                f"{ZERO_REWRITE_NOTICE}"
            ),
            next_command="aw migrate artifact-ids",
        )

    already_enabled = (
        effective_mode == "id10" and not raw_malformed and raw_mode == "id10"
    )
    if already_enabled:
        summary = (
            f"Artifact ID issuance mode is already 'id10' in {project_json_rel}; "
            f"no config change is needed. {ZERO_REWRITE_NOTICE}"
        )
        status = "ok"
        next_cmd = "aw migrate artifact-ids --pause"
    else:
        malformed_note = (
            f" (stored raw value {raw_mode!r} is malformed and falls back to 'id6')"
            if raw_malformed
            else ""
        )
        summary = (
            f"Preflight passed. Current effective issuance mode is '{effective_mode}'{malformed_note}; "
            f"applying will set {config.ARTIFACT_IDS_POLICY_KEY}.issuance_mode to 'id10' "
            f"in {project_json_rel}. {ZERO_REWRITE_NOTICE}"
        )
        status = "preview"
        next_cmd = f"aw migrate artifact-ids --apply --preview-token {token}"

    return ArtifactIdsReport(
        action="preview",
        ok=True,
        exit_code=0,
        status=status,
        applied=False,
        changed=False,
        idempotent_noop=already_enabled,
        previous_effective_mode=effective_mode,
        effective_issuance_mode=effective_mode,
        raw_issuance_mode=raw_mode,
        raw_issuance_mode_present=raw_present,
        raw_issuance_mode_malformed=raw_malformed,
        target_issuance_mode="id10",
        project_json_rel=project_json_rel,
        project_json_path=project_json,
        project_json_sha256=cfg_sha256,
        metadata_schema=schema_val,
        pending_migrations=pending_names,
        layout_state=layout_state,
        reader_ready=reader_ok,
        preview_token=token,
        stale_token=False,
        zero_rewrite_notice=ZERO_REWRITE_NOTICE,
        conditions=conditions,
        warnings=tuple(mode_warnings),
        summary=summary,
        next_command=next_cmd,
    )


def apply_enable(
    repo: Union[str, Path],
    *,
    preview_token: Optional[str],
    lock_timeout: Optional[float] = None,
) -> ArtifactIdsReport:
    """Explicitly enable ``artifact_ids.issuance_mode = "id10"`` under the allocation lock."""
    repo_path = Path(repo)
    project_json = chain._resolve_project_json(repo_path)
    project_json_rel = _relative_display_path(project_json, repo_path)

    cleaned_token = (preview_token or "").strip()
    if not cleaned_token:
        return ArtifactIdsReport(
            action="apply",
            ok=False,
            exit_code=2,
            status="cannot-run",
            applied=False,
            changed=False,
            idempotent_noop=False,
            previous_effective_mode=config.ARTIFACT_ID_ISSUANCE_MODE_DEFAULT,
            effective_issuance_mode=config.ARTIFACT_ID_ISSUANCE_MODE_DEFAULT,
            raw_issuance_mode=None,
            raw_issuance_mode_present=False,
            raw_issuance_mode_malformed=False,
            target_issuance_mode="id10",
            project_json_rel=project_json_rel,
            project_json_path=project_json,
            project_json_sha256=_ABSENT_SHA256,
            metadata_schema=None,
            pending_migrations=(),
            layout_state="unchecked",
            reader_ready=False,
            preview_token=None,
            stale_token=False,
            zero_rewrite_notice=ZERO_REWRITE_NOTICE,
            conditions=(),
            warnings=(),
            summary=(
                "--apply requires --preview-token <digest> from a current preview run. "
                "Run 'aw migrate artifact-ids' first."
            ),
            next_command="aw migrate artifact-ids",
        )

    lock_kwargs: Dict[str, Any] = {}
    if lock_timeout is not None:
        lock_kwargs["timeout"] = lock_timeout

    try:
        with artifact_core.artifact_allocation_lock(repo_path, **lock_kwargs):
            (
                project_json,
                project_json_rel,
                parsed_cfg,
                cfg_sha256,
                file_existed,
                effective_mode,
                raw_mode,
                raw_present,
                raw_malformed,
                mode_warnings,
                schema_val,
                pending_names,
                layout_state,
                reader_ok,
                conditions,
                current_token,
            ) = _evaluate_full_preflight(repo_path)

            failed = tuple(c for c in conditions if not c.passed)
            if failed:
                names = ", ".join(c.name for c in failed)
                return ArtifactIdsReport(
                    action="apply",
                    ok=False,
                    exit_code=1,
                    status="fail",
                    applied=False,
                    changed=False,
                    idempotent_noop=False,
                    previous_effective_mode=effective_mode,
                    effective_issuance_mode=effective_mode,
                    raw_issuance_mode=raw_mode,
                    raw_issuance_mode_present=raw_present,
                    raw_issuance_mode_malformed=raw_malformed,
                    target_issuance_mode="id10",
                    project_json_rel=project_json_rel,
                    project_json_path=project_json,
                    project_json_sha256=cfg_sha256,
                    metadata_schema=schema_val,
                    pending_migrations=pending_names,
                    layout_state=layout_state,
                    reader_ready=reader_ok,
                    preview_token=current_token,
                    stale_token=False,
                    zero_rewrite_notice=ZERO_REWRITE_NOTICE,
                    conditions=conditions,
                    warnings=tuple(mode_warnings),
                    summary=(
                        f"Refused --apply: {len(failed)} prerequisite check(s) failed ({names}); "
                        f"{project_json_rel} left unchanged."
                    ),
                    next_command="aw migrate artifact-ids",
                )

            if not hmac.compare_digest(cleaned_token, current_token):
                stale_cond = PreflightCondition(
                    name="PREVIEW_TOKEN",
                    passed=False,
                    detail=(
                        "Supplied --preview-token does not match current repository state "
                        "(repository configuration or preflight inputs changed after preview)."
                    ),
                    remedy=(
                        "Re-run 'aw migrate artifact-ids' to inspect current state and obtain "
                        "a fresh --preview-token."
                    ),
                )
                return ArtifactIdsReport(
                    action="apply",
                    ok=False,
                    exit_code=1,
                    status="fail",
                    applied=False,
                    changed=False,
                    idempotent_noop=False,
                    previous_effective_mode=effective_mode,
                    effective_issuance_mode=effective_mode,
                    raw_issuance_mode=raw_mode,
                    raw_issuance_mode_present=raw_present,
                    raw_issuance_mode_malformed=raw_malformed,
                    target_issuance_mode="id10",
                    project_json_rel=project_json_rel,
                    project_json_path=project_json,
                    project_json_sha256=cfg_sha256,
                    metadata_schema=schema_val,
                    pending_migrations=pending_names,
                    layout_state=layout_state,
                    reader_ready=reader_ok,
                    preview_token=current_token,
                    stale_token=True,
                    zero_rewrite_notice=ZERO_REWRITE_NOTICE,
                    conditions=(*conditions, stale_cond),
                    warnings=tuple(mode_warnings),
                    summary=(
                        f"Refused --apply: preview token is stale because repository state "
                        f"changed after preview; {project_json_rel} left unchanged."
                    ),
                    next_command="aw migrate artifact-ids",
                )

            if effective_mode == "id10" and not raw_malformed and raw_mode == "id10":
                return ArtifactIdsReport(
                    action="apply",
                    ok=True,
                    exit_code=0,
                    status="ok",
                    applied=False,
                    changed=False,
                    idempotent_noop=True,
                    previous_effective_mode="id10",
                    effective_issuance_mode="id10",
                    raw_issuance_mode="id10",
                    raw_issuance_mode_present=True,
                    raw_issuance_mode_malformed=False,
                    target_issuance_mode="id10",
                    project_json_rel=project_json_rel,
                    project_json_path=project_json,
                    project_json_sha256=cfg_sha256,
                    metadata_schema=schema_val,
                    pending_migrations=pending_names,
                    layout_state=layout_state,
                    reader_ready=reader_ok,
                    preview_token=current_token,
                    stale_token=False,
                    zero_rewrite_notice=ZERO_REWRITE_NOTICE,
                    conditions=conditions,
                    warnings=tuple(mode_warnings),
                    summary=(
                        f"No-op: {config.ARTIFACT_IDS_POLICY_KEY}.issuance_mode is already 'id10' "
                        f"in {project_json_rel}; no files modified. {ZERO_REWRITE_NOTICE}"
                    ),
                    next_command="aw check",
                )

            new_sha256 = _write_issuance_mode_atomic(
                project_json,
                parsed_cfg if parsed_cfg is not None else {},
                file_existed=file_existed,
                target_mode="id10",
            )
            return ArtifactIdsReport(
                action="apply",
                ok=True,
                exit_code=0,
                status="ok",
                applied=True,
                changed=True,
                idempotent_noop=False,
                previous_effective_mode=effective_mode,
                effective_issuance_mode="id10",
                raw_issuance_mode="id10",
                raw_issuance_mode_present=True,
                raw_issuance_mode_malformed=False,
                target_issuance_mode="id10",
                project_json_rel=project_json_rel,
                project_json_path=project_json,
                project_json_sha256=new_sha256,
                metadata_schema=schema_val,
                pending_migrations=pending_names,
                layout_state=layout_state,
                reader_ready=reader_ok,
                preview_token=current_token,
                stale_token=False,
                zero_rewrite_notice=ZERO_REWRITE_NOTICE,
                conditions=conditions,
                warnings=tuple(mode_warnings),
                summary=(
                    f"Enabled 'id10' artifact ID issuance in {project_json_rel}. "
                    f"{ZERO_REWRITE_NOTICE}"
                ),
                next_command="aw check",
            )
    except artifact_core.ArtifactIdAllocationError as exc:
        lock_cond = PreflightCondition(
            name="ALLOCATION_LOCK",
            passed=False,
            detail=_sanitize_text(str(exc), repo_path, project_json),
            remedy="Wait for concurrent artifact allocation to finish and retry.",
        )
        return ArtifactIdsReport(
            action="apply",
            ok=False,
            exit_code=1,
            status="fail",
            applied=False,
            changed=False,
            idempotent_noop=False,
            previous_effective_mode=config.ARTIFACT_ID_ISSUANCE_MODE_DEFAULT,
            effective_issuance_mode=config.ARTIFACT_ID_ISSUANCE_MODE_DEFAULT,
            raw_issuance_mode=None,
            raw_issuance_mode_present=False,
            raw_issuance_mode_malformed=False,
            target_issuance_mode="id10",
            project_json_rel=project_json_rel,
            project_json_path=project_json,
            project_json_sha256=_ABSENT_SHA256,
            metadata_schema=None,
            pending_migrations=(),
            layout_state="unchecked",
            reader_ready=False,
            preview_token=None,
            stale_token=False,
            zero_rewrite_notice=ZERO_REWRITE_NOTICE,
            conditions=(lock_cond,),
            warnings=(),
            summary=(
                f"Refused --apply: failed to acquire artifact allocation lock; "
                f"{project_json_rel} left unchanged."
            ),
            next_command="aw migrate artifact-ids",
        )


def pause_issuance(
    repo: Union[str, Path],
    *,
    preview_token: Optional[str] = None,
    lock_timeout: Optional[float] = None,
) -> ArtifactIdsReport:
    """Revert future artifact ID minting to ``"id6"`` while preserving dual-format reads."""
    repo_path = Path(repo)
    project_json = chain._resolve_project_json(repo_path)
    project_json_rel = _relative_display_path(project_json, repo_path)

    if preview_token is not None and preview_token.strip():
        return ArtifactIdsReport(
            action="pause",
            ok=False,
            exit_code=2,
            status="cannot-run",
            applied=False,
            changed=False,
            idempotent_noop=False,
            previous_effective_mode=config.ARTIFACT_ID_ISSUANCE_MODE_DEFAULT,
            effective_issuance_mode=config.ARTIFACT_ID_ISSUANCE_MODE_DEFAULT,
            raw_issuance_mode=None,
            raw_issuance_mode_present=False,
            raw_issuance_mode_malformed=False,
            target_issuance_mode="id6",
            project_json_rel=project_json_rel,
            project_json_path=project_json,
            project_json_sha256=_ABSENT_SHA256,
            metadata_schema=None,
            pending_migrations=(),
            layout_state="unchecked",
            reader_ready=False,
            preview_token=None,
            stale_token=False,
            zero_rewrite_notice=ZERO_REWRITE_NOTICE,
            conditions=(),
            warnings=(),
            summary="--pause does not accept --preview-token; run 'aw migrate artifact-ids --pause'.",
            next_command="aw migrate artifact-ids --pause",
        )

    lock_kwargs: Dict[str, Any] = {}
    if lock_timeout is not None:
        lock_kwargs["timeout"] = lock_timeout

    try:
        with artifact_core.artifact_allocation_lock(repo_path, **lock_kwargs):
            config_cond, parsed_cfg, cfg_sha256, file_existed = _check_config_state(
                repo_path, project_json, project_json_rel
            )
            wt_cond, lock_cond = _check_worktree_and_lock_conditions(
                repo_path, project_json
            )
            conditions = (config_cond, wt_cond, lock_cond)

            effective_mode, raw_mode, raw_present, raw_malformed, mode_warnings = (
                _inspect_issuance_mode(repo_path, project_json, parsed_cfg)
            )
            failed = tuple(c for c in conditions if not c.passed)
            if failed:
                names = ", ".join(c.name for c in failed)
                return ArtifactIdsReport(
                    action="pause",
                    ok=False,
                    exit_code=1,
                    status="fail",
                    applied=False,
                    changed=False,
                    idempotent_noop=False,
                    previous_effective_mode=effective_mode,
                    effective_issuance_mode=effective_mode,
                    raw_issuance_mode=raw_mode,
                    raw_issuance_mode_present=raw_present,
                    raw_issuance_mode_malformed=raw_malformed,
                    target_issuance_mode="id6",
                    project_json_rel=project_json_rel,
                    project_json_path=project_json,
                    project_json_sha256=cfg_sha256,
                    metadata_schema=None,
                    pending_migrations=(),
                    layout_state="skipped",
                    reader_ready=False,
                    preview_token=None,
                    stale_token=False,
                    zero_rewrite_notice=ZERO_REWRITE_NOTICE,
                    conditions=conditions,
                    warnings=tuple(mode_warnings),
                    summary=(
                        f"Refused --pause: {len(failed)} safety check(s) failed ({names}); "
                        f"{project_json_rel} left unchanged."
                    ),
                    next_command="aw migrate artifact-ids --pause",
                )

            if effective_mode == "id6" and not raw_malformed:
                return ArtifactIdsReport(
                    action="pause",
                    ok=True,
                    exit_code=0,
                    status="ok",
                    applied=False,
                    changed=False,
                    idempotent_noop=True,
                    previous_effective_mode="id6",
                    effective_issuance_mode="id6",
                    raw_issuance_mode=raw_mode,
                    raw_issuance_mode_present=raw_present,
                    raw_issuance_mode_malformed=False,
                    target_issuance_mode="id6",
                    project_json_rel=project_json_rel,
                    project_json_path=project_json,
                    project_json_sha256=cfg_sha256,
                    metadata_schema=None,
                    pending_migrations=(),
                    layout_state="skipped",
                    reader_ready=False,
                    preview_token=None,
                    stale_token=False,
                    zero_rewrite_notice=ZERO_REWRITE_NOTICE,
                    conditions=conditions,
                    warnings=tuple(mode_warnings),
                    summary=(
                        f"No-op: artifact ID issuance mode is already 'id6' "
                        f"in {project_json_rel}; no files modified. {ZERO_REWRITE_NOTICE}"
                    ),
                    next_command="aw check",
                )

            new_sha256 = _write_issuance_mode_atomic(
                project_json,
                parsed_cfg if parsed_cfg is not None else {},
                file_existed=file_existed,
                target_mode="id6",
            )
            return ArtifactIdsReport(
                action="pause",
                ok=True,
                exit_code=0,
                status="ok",
                applied=True,
                changed=True,
                idempotent_noop=False,
                previous_effective_mode=effective_mode,
                effective_issuance_mode="id6",
                raw_issuance_mode="id6",
                raw_issuance_mode_present=True,
                raw_issuance_mode_malformed=False,
                target_issuance_mode="id6",
                project_json_rel=project_json_rel,
                project_json_path=project_json,
                project_json_sha256=new_sha256,
                metadata_schema=None,
                pending_migrations=(),
                layout_state="skipped",
                reader_ready=False,
                preview_token=None,
                stale_token=False,
                zero_rewrite_notice=ZERO_REWRITE_NOTICE,
                conditions=conditions,
                warnings=tuple(mode_warnings),
                summary=(
                    f"Paused id10 issuance: set {config.ARTIFACT_IDS_POLICY_KEY}.issuance_mode "
                    f"to 'id6' in {project_json_rel}. Existing id10 artifacts remain readable "
                    f"and mnemonic setid rules remain active. {ZERO_REWRITE_NOTICE}"
                ),
                next_command="aw check",
            )
    except artifact_core.ArtifactIdAllocationError as exc:
        lock_cond = PreflightCondition(
            name="ALLOCATION_LOCK",
            passed=False,
            detail=_sanitize_text(str(exc), repo_path, project_json),
            remedy="Wait for concurrent artifact allocation to finish and retry.",
        )
        return ArtifactIdsReport(
            action="pause",
            ok=False,
            exit_code=1,
            status="fail",
            applied=False,
            changed=False,
            idempotent_noop=False,
            previous_effective_mode=config.ARTIFACT_ID_ISSUANCE_MODE_DEFAULT,
            effective_issuance_mode=config.ARTIFACT_ID_ISSUANCE_MODE_DEFAULT,
            raw_issuance_mode=None,
            raw_issuance_mode_present=False,
            raw_issuance_mode_malformed=False,
            target_issuance_mode="id6",
            project_json_rel=project_json_rel,
            project_json_path=project_json,
            project_json_sha256=_ABSENT_SHA256,
            metadata_schema=None,
            pending_migrations=(),
            layout_state="skipped",
            reader_ready=False,
            preview_token=None,
            stale_token=False,
            zero_rewrite_notice=ZERO_REWRITE_NOTICE,
            conditions=(lock_cond,),
            warnings=(),
            summary=(
                f"Refused --pause: failed to acquire artifact allocation lock; "
                f"{project_json_rel} left unchanged."
            ),
            next_command="aw migrate artifact-ids --pause",
        )


def run(
    repo: Union[str, Path],
    *,
    apply: bool = False,
    pause: bool = False,
    preview_token: Optional[str] = None,
    lock_timeout: Optional[float] = None,
) -> ArtifactIdsReport:
    """Dispatch preview (default), explicit ``--apply``, or ``--pause``."""
    if apply and pause:
        raise ValueError("Cannot combine apply=True and pause=True")
    if apply:
        return apply_enable(
            repo, preview_token=preview_token, lock_timeout=lock_timeout
        )
    if pause:
        return pause_issuance(
            repo, preview_token=preview_token, lock_timeout=lock_timeout
        )
    return preview(repo)
