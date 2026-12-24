"""`aw doctor`: a comprehensive, read-only deep repo inspector that aggregates and reports health
signals across git state, framework configuration, version currency, cross-tree attention,
artifact schema/contract integrity, release gates, and local security/leak hygiene into one
structured, actionable report. Composes existing checks; reimplements none; writes nothing."""

from __future__ import annotations

import json
import re
import subprocess
import sys
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Set, Tuple

from agent_workflows import agent_schema
from agent_workflows import artifact_core as core
from agent_workflows import attention as attention_mod
from agent_workflows import (
    check_engine,
    completion,
    engine,
    instruction_budget,
    leak_sanitizer,
    project_context,
    versioning,
)
from agent_workflows import term as T
from agent_workflows.renderers import get_renderer
from agent_workflows.result_types import (
    CommandResult,
    Diagnostic,
    Evidence,
    NextAction,
    OutputContext,
    OutputMode,
    select_output,
)


@dataclass
class GitProbeResult:
    available: bool = False
    branch: str = ""
    upstream: str = ""
    ahead: int = 0
    behind: int = 0
    staged: List[Tuple[str, str]] = field(default_factory=list)  # (code, path)
    modified: List[Tuple[str, str]] = field(default_factory=list)  # (code, path)
    untracked: List[str] = field(default_factory=list)
    conflicts: List[str] = field(default_factory=list)
    drift: List[core.Drift] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "available": self.available,
            "branch": self.branch,
            "upstream": self.upstream,
            "ahead": self.ahead,
            "behind": self.behind,
            "staged": self.staged,
            "modified": self.modified,
            "untracked": self.untracked,
            "conflicts": self.conflicts,
            "drift": [
                {"location": d.location, "rule": d.rule, "detail": d.detail}
                for d in self.drift
            ],
        }


@dataclass
class EnvironmentProbeResult:
    is_source_repo: bool = False
    installed_version: Optional[str] = None
    packaged_version: str = ""
    version_status: str = "current"
    layout: str = "none"  # ".aw", ".agents", or "unconfigured"
    preset: Optional[str] = None
    backend: Optional[str] = None
    setup_needed: bool = False
    # awpypi: the latest version published on PyPI, when an OPT-IN network probe ran.
    # None means "not known" (probe not requested, offline, timeout, unpublished, or parse
    # error) and is never reported as an upgrade signal. `pypi_checked` distinguishes
    # "we did not look" from "we looked and learned nothing".
    pypi_latest: Optional[str] = None
    pypi_checked: bool = False
    artifact_id_issuance_mode: Optional[str] = None
    artifact_id_issuance_source: str = "unapplicable"
    artifact_id_advisory: Optional[str] = None
    completion_checks: List[Dict[str, Any]] = field(default_factory=list)
    drift: List[core.Drift] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "is_source_repo": self.is_source_repo,
            "installed_version": self.installed_version,
            "packaged_version": self.packaged_version,
            "version_status": self.version_status,
            "layout": self.layout,
            "preset": self.preset,
            "backend": self.backend,
            "setup_needed": self.setup_needed,
            "pypi_latest": self.pypi_latest,
            "pypi_checked": self.pypi_checked,
            "artifact_id_issuance_mode": self.artifact_id_issuance_mode,
            "artifact_id_issuance_source": self.artifact_id_issuance_source,
            "artifact_id_advisory": self.artifact_id_advisory,
            "completion_checks": list(self.completion_checks),
            "drift": [
                {"location": d.location, "rule": d.rule, "detail": d.detail}
                for d in self.drift
            ],
        }


@dataclass
class AttentionProbeResult:
    total_items: int = 0
    by_class: Dict[str, int] = field(default_factory=dict)
    active_release: Optional[str] = None
    release_blockers: List[str] = field(default_factory=list)
    drift: List[core.Drift] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "total_items": self.total_items,
            "by_class": self.by_class,
            "active_release": self.active_release,
            "release_blockers": self.release_blockers,
            "drift": [
                {"location": d.location, "rule": d.rule, "detail": d.detail}
                for d in self.drift
            ],
        }


@dataclass
class ArtifactsProbeResult:
    type_counts: Dict[str, int] = field(default_factory=dict)
    type_drift: Dict[str, List[core.Drift]] = field(default_factory=dict)
    executed_warnings: List[core.Drift] = field(default_factory=list)
    untracked_skipped: int = 0
    all_drift: List[core.Drift] = field(default_factory=list)
    # IPD 64bof-puw74 E-04: the shared artifact location/status audit's findings, kept as their own list
    # because they are ADVISORY (`info` severity, so `core.drift_exit_code` does not fail on them)
    # and must be visible as facts without changing the exit code on introduction.
    audit_advisories: List[core.Drift] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "type_counts": self.type_counts,
            "type_drift": {
                k: [
                    {"location": d.location, "rule": d.rule, "detail": d.detail}
                    for d in v
                ]
                for k, v in self.type_drift.items()
            },
            "executed_warnings": [
                {"location": d.location, "rule": d.rule, "detail": d.detail}
                for d in self.executed_warnings
            ],
            "untracked_skipped": self.untracked_skipped,
            "audit_advisories": [
                {"location": d.location, "rule": d.rule, "detail": d.detail}
                for d in self.audit_advisories
            ],
            "all_drift": [
                {"location": d.location, "rule": d.rule, "detail": d.detail}
                for d in self.all_drift
            ],
        }


def _canonical_sanitizer_severity(severity: Optional[str]) -> str:
    """Map leak_sanitizer severity ('fail' / 'warn') to canonical ('error' / 'warning').

    Matches the mapping leak_sanitizer uses at its CommandResult boundary:
    'fail' -> 'error', 'warn' -> 'warning'. Unrecognized or empty values fall
    back conservatively to 'error'.

    DO NOT MAP 'warn' TO 'info': core.drift_exit_code returns 0 only when every
    drift is 'info', so 'warning' is exit-neutral while 'info' would silently stop
    a leak finding from failing aw doctor (F-07).
    """
    if severity == "warn":
        return "warning"
    return "error"


@dataclass
class SanitizerProbeResult:
    scanned_files: int = 0
    findings: List[leak_sanitizer.Finding] = field(default_factory=list)
    drift: List[core.Drift] = field(default_factory=list)
    muted: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "scanned_files": self.scanned_files,
            "muted": self.muted,
            "findings": [
                {
                    "location": f.location,
                    "line_number": getattr(f, "line_number", None),
                    "rule": f.rule,
                    "severity": _canonical_sanitizer_severity(
                        getattr(f, "severity", "error")
                    ),
                    "snippet": f.snippet,
                }
                for f in self.findings
            ],
            "drift": [
                {"location": d.location, "rule": d.rule, "detail": d.detail}
                for d in self.drift
            ],
        }


@dataclass
class InstructionBudgetProbeResult:
    host: str = "codex"
    cwd: str = "."
    codex_spec_version: str = instruction_budget.CODEX_SPEC_VERSION
    eligible_files: List[Dict[str, Any]] = field(default_factory=list)
    unreadable_files: List[Dict[str, Any]] = field(default_factory=list)
    total_bytes: int = 0
    aw_block_bytes: int = 0
    project_owned_bytes: int = 0
    effective_limit_bytes: Optional[int] = None
    limit_state: str = instruction_budget.LIMIT_STATE_UNKNOWN
    limit_source_note: str = ""
    excess_bytes: int = 0
    remaining_bytes: Optional[int] = None
    first_affected_file: Optional[str] = None
    omitted_later_files: List[str] = field(default_factory=list)
    primary_cause: str = instruction_budget.PRIMARY_CAUSE_NONE
    drift: List[core.Drift] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "host": self.host,
            "cwd": self.cwd,
            "codex_spec_version": self.codex_spec_version,
            "eligible_files": list(self.eligible_files),
            "unreadable_files": list(self.unreadable_files),
            "total_bytes": self.total_bytes,
            "aw_block_bytes": self.aw_block_bytes,
            "project_owned_bytes": self.project_owned_bytes,
            "effective_limit_bytes": self.effective_limit_bytes,
            "limit_state": self.limit_state,
            "limit_source_note": self.limit_source_note,
            "excess_bytes": self.excess_bytes,
            "remaining_bytes": self.remaining_bytes,
            "first_affected_file": self.first_affected_file,
            "omitted_later_files": list(self.omitted_later_files),
            "primary_cause": self.primary_cause,
            "drift": [
                {"location": d.location, "rule": d.rule, "detail": d.detail}
                for d in self.drift
            ],
        }


@dataclass
class InstalledDocParityEntry:
    path: str
    classification: str  # "current", "known-stale", or "user-owned"
    template_name: str
    dangling_references: List[str] = field(default_factory=list)
    legacy_agents_references: List[str] = field(default_factory=list)
    boilerplate_signals: List[str] = field(default_factory=list)
    recommended_action: str = "none"  # "none", "aw install", or "doc-cleanup"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "path": self.path,
            "classification": self.classification,
            "template_name": self.template_name,
            "dangling_references": list(self.dangling_references),
            "legacy_agents_references": list(self.legacy_agents_references),
            "boilerplate_signals": list(self.boilerplate_signals),
            "recommended_action": self.recommended_action,
        }


@dataclass
class DoctorReport:
    repo_root: Path
    git: GitProbeResult
    env: EnvironmentProbeResult
    attention: AttentionProbeResult
    artifacts: ArtifactsProbeResult
    sanitizer: SanitizerProbeResult
    doc_references: List[core.Drift] = field(default_factory=list)
    doc_parity: List[InstalledDocParityEntry] = field(default_factory=list)
    all_drift: List[core.Drift] = field(default_factory=list)
    instruction_budget: InstructionBudgetProbeResult = field(
        default_factory=InstructionBudgetProbeResult
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "repo_root": str(self.repo_root),
            "git": self.git.to_dict(),
            "env": self.env.to_dict(),
            "attention": self.attention.to_dict(),
            "artifacts": self.artifacts.to_dict(),
            "sanitizer": self.sanitizer.to_dict(),
            "doc_references": [
                {"location": d.location, "rule": d.rule, "detail": d.detail}
                for d in self.doc_references
            ],
            "doc_parity": [e.to_dict() for e in self.doc_parity],
            "instruction_budget": self.instruction_budget.to_dict(),
            "all_drift": [
                {"location": d.location, "rule": d.rule, "detail": d.detail}
                for d in self.all_drift
            ],
        }


# --------------------------------------------------------------------------------------
# Probes
# --------------------------------------------------------------------------------------


def probe_git(repo_root: Path) -> GitProbeResult:
    """Inspect git branch, upstream sync status, staged changes, unstaged modifications,
    and untracked files."""
    res = GitProbeResult()
    try:
        if not engine.git_available(repo_root):
            return res
        res.available = True

        proc = subprocess.run(
            ["git", "--no-optional-locks", "status", "--porcelain=v1", "-b", "-uall"],
            cwd=str(repo_root),
            capture_output=True,
            text=True,
            shell=False,
        )
        if proc.returncode != 0:
            res.drift.append(
                core.Drift("<git>", "doctor.probe-failed", "git status failed")
            )
            return res

        lines = proc.stdout.splitlines()
        if lines:
            header = lines[0]
            # Parse `## branch...upstream [ahead X, behind Y]` or `## HEAD (no branch)`
            if header.startswith("## "):
                head_info = header[3:].strip()
                if "..." in head_info:
                    b_part, rest = head_info.split("...", 1)
                    res.branch = b_part.strip()
                    if "[" in rest and "]" in rest:
                        u_part, track = rest.split("[", 1)
                        res.upstream = u_part.strip()
                        track = track.rstrip("]")
                        for part in track.split(","):
                            part = part.strip()
                            if part.startswith("ahead "):
                                try:
                                    res.ahead = int(part.split()[1])
                                except ValueError:
                                    pass
                            elif part.startswith("behind "):
                                try:
                                    res.behind = int(part.split()[1])
                                except ValueError:
                                    pass
                    else:
                        res.upstream = rest.strip()
                else:
                    res.branch = head_info

            for line in lines[1:]:
                if not line or len(line) < 3:
                    continue
                code = line[:2]
                path = line[3:].strip()
                # Conflicts
                if code in ("UU", "AA", "DD", "UD", "DU", "AU", "UA"):
                    res.conflicts.append(path)
                    res.drift.append(
                        core.Drift(
                            path, "doctor.git-conflict", f"unmerged conflict ({code})"
                        )
                    )
                elif code == "??":
                    res.untracked.append(path)
                    res.drift.append(
                        core.Drift(path, "doctor.git-untracked", "untracked file")
                    )
                else:
                    x, y = code[0], code[1]
                    if x in "MADRC":
                        res.staged.append((x, path))
                        res.drift.append(
                            core.Drift(
                                path, "doctor.git-staged", f"staged change ({x})"
                            )
                        )
                    if y in "MD":
                        res.modified.append((y, path))
                        res.drift.append(
                            core.Drift(
                                path,
                                "doctor.git-dirty",
                                f"uncommitted modification ({y})",
                            )
                        )
    except Exception as exc:
        res.drift.append(core.Drift("<git>", "doctor.probe-failed", str(exc)[:120]))
    return res


def probe_completion_loaders(
    *,
    shells: Optional[Sequence[str]] = None,
    is_installed_fn: Optional[Callable[[str], bool]] = None,
    status_fn: Optional[Callable[[str], Any]] = None,
) -> Tuple[List[Dict[str, Any]], List[core.Drift]]:
    """Verify shell completion-loader reachability for installed drop-in completions.

    Skips uninstalled shells without spawning any subprocess. Emits a ``warning``-severity
    ``doctor.completion-loader-inactive`` drift only when ``status.reachable == REACHABLE_NO``;
    emits no drift for ``REACHABLE_YES`` or ``REACHABLE_UNKNOWN``.
    """
    checks: List[Dict[str, Any]] = []
    drifts: List[core.Drift] = []
    installed_check = is_installed_fn or completion.is_completion_installed
    query_status = status_fn or completion.completion_framework_status

    for shell in shells if shells is not None else completion.SUPPORTED_SHELLS:
        if not installed_check(shell):
            continue
        dropin_dir = str(completion.resolve_completion_dir(shell))
        status = query_status(shell)
        present = bool(getattr(status, "present", False))
        reachable = str(getattr(status, "reachable", completion.REACHABLE_UNKNOWN))
        reason = str(getattr(status, "detail", "") or "")
        checks.append(
            {
                "shell": shell,
                "dropin_dir": dropin_dir,
                "present": present,
                "reachable": reachable,
                "detail": reason,
            }
        )
        if reachable == completion.REACHABLE_NO:
            detail = (
                f"{shell} completion drop-in in {dropin_dir} cannot load in an "
                f"interactive shell ({reason or 'completion loader is inactive'})"
            )
            drifts.append(
                core.Drift(
                    location="<completion>",
                    rule="doctor.completion-loader-inactive",
                    detail=detail,
                    severity="warning",
                    recovery=f"aw completion install --shell {shell}",
                )
            )
    return checks, drifts


def probe_environment(
    repo_root: Path, *, check_pypi: bool = False
) -> EnvironmentProbeResult:
    """Inspect framework layout, configuration preset/backend, and version currency.

    ``check_pypi`` (awpypi) opts INTO a network lookup of the latest published release. It is
    OFF by default so `aw doctor` stays offline, deterministic, and fast unless the caller
    asks; the probe degrades to "unknown" on any failure and never turns a network problem
    into a repo finding.
    """
    res = EnvironmentProbeResult()
    try:
        # Detect framework source repository
        if (repo_root / "agent_workflows").is_dir() and (
            repo_root / "pyproject.toml"
        ).is_file():
            try:
                pyproject = (repo_root / "pyproject.toml").read_text(encoding="utf-8")
                if 'name = "agent-workflows"' in pyproject:
                    res.is_source_repo = True
            except OSError:
                pass

        # Layout & config. The split-brain question is answered by the ONE shared CONTENT-AWARE
        # detector `cli._split_brain_guard` already consumes (migleftover Order 01, 26fit-coj80 E-06),
        # not by a bare `.agents/`-exists test. Two reasons, both measured:
        #   1. `.agents/skills` is the INTENDED skills location for BOTH layouts
        #      (engine.SKILLS_DIR / resolve_skills_dir), so `.agents/` is a PERMANENT resident of a
        #      fully migrated repo. An existence test therefore reports split-brain FOREVER after a
        #      perfectly clean migration, and no amount of leftover cleanup can ever fix it.
        #   2. The two detectors DISAGREED. On a residue-only fixture (empty
        #      `.agents/workflows/*/tools` dirs plus `.agents/README.md`),
        #      `engine.detect_split_brain_layout` returned False while this probe reported
        #      `.aw + .agents (dual layout / split-brain)` and advised `aw migrate-layout`, a
        #      migration that had already run and that re-running clears nothing.
        # `detect_split_brain_layout` walks `.agents/workflows` and is True only for a non-empty,
        # non-cruft FILE, so a GENUINE split-brain is still reported. Reusing it means `aw doctor`,
        # `aw check`, and the install guard cannot report this condition differently.
        has_home_clean = project_context.home_configured_root(repo_root)
        has_aw = (repo_root / ".aw").is_dir() or has_home_clean
        has_agents = (repo_root / ".agents").is_dir()
        if has_aw and engine.detect_split_brain_layout(repo_root):
            res.layout = ".aw + .agents (dual layout / split-brain)"
            res.drift.append(
                core.Drift(
                    "<layout>",
                    "doctor.layout-split-brain",
                    "both .aw/system and LIVE .agents/workflows content exist simultaneously; "
                    "run 'aw migrate-layout' to consolidate",
                )
            )
        elif has_aw:
            if not (repo_root / ".aw").is_dir() and has_home_clean:
                res.layout = "home (clean-target)"
            else:
                res.layout = ".aw"
        elif has_agents:
            res.layout = ".agents"
        else:
            res.layout = "unconfigured"

        # Preset / records backend, via the ONE shared reader `aw status` also uses, so the two
        # commands cannot diverge (21fur-xuc18 E-02). This probe formerly read `.aw/config.json`, a file
        # no layout creates, and so blanked both fields on every correctly installed repo.
        identity = project_context.read_project_identity(repo_root)
        res.preset = identity["preset"]
        res.backend = identity["records_backend"]

        # Versioning: delegate to the SINGLE authority for "what version is installed here"
        # (21fur-xuc18 E-01). Hand-rolling the probe here read `.aw/VERSION` and `.agents/VERSION`,
        # neither of which any layout writes, so a healthy install reported `not installed`.
        # `read_installed_version` returns None when not installed, which is exactly the value
        # this field already carried in that case, so the drift/report contract is unchanged.
        res.installed_version = engine.read_installed_version(repo_root)

        try:
            res.packaged_version = versioning.resolve_version(
                engine.resolve_source_root(None)
            )
        except Exception:
            res.packaged_version = ""

        if not res.is_source_repo:
            res.version_status = versioning.status(
                res.installed_version, res.packaged_version
            )
            if res.version_status in ("stale", "unknown", "not-installed"):
                res.drift.append(
                    core.Drift(
                        "<version>",
                        f"doctor.version-{res.version_status}",
                        f"installed={res.installed_version!r} packaged={res.packaged_version!r}",
                    )
                )

        # awpypi: OPT-IN "is a newer release published?" probe. Compared against the version
        # actually RUNNING (packaged_version), not the per-repo installed marker, because a new
        # PyPI release is upgraded with `pip install -U`, which replaces the running package.
        # A dev/dirty checkout is skipped: it is normal and expected for a source tree to sit
        # ahead of the last published release, so reporting that as an upgrade would be noise.
        if check_pypi:
            res.pypi_checked = True
            res.pypi_latest = versioning.latest_pypi_version("agent-workflows")
            running = res.packaged_version
            running_parsed = versioning.parse_our_version(running) if running else None
            is_dev_build = bool(running and (".dev" in running or "+" in running))
            if (
                res.pypi_latest
                and running_parsed is not None
                and not is_dev_build
                and versioning.compare(res.pypi_latest, running) > 0
            ):
                res.drift.append(
                    core.Drift(
                        "<pypi>",
                        "doctor.pypi-update-available",
                        f"running={running!r} published={res.pypi_latest!r}",
                    )
                )

        # Stale local build check (IPD 43pit-joc57 / E-04)
        stale_build_drift = check_stale_build()
        if stale_build_drift is not None:
            res.drift.append(stale_build_drift)

        # wslayout Order 05 (97hag-wup16), spec 69pev-qin86 Section 6.2: the emitted machine-readable layout
        # document is absent from, or stale relative to, an INSTALLED workspace. Attached to THIS
        # probe (rather than `probe_artifacts`) because this probe already owns every layout and
        # version question - it is what emits `doctor.layout-split-brain` above and the
        # `doctor.version-*` family - and the finding is about a generated SYSTEM file, not about any
        # record type. It delegates to the SAME `check_engine.check_system_layout` that `aw check`
        # calls, so `aw doctor` and `aw check` cannot report this condition differently. Its own
        # try/except keeps a failure here from costing the rest of the environment probe.
        try:
            res.drift.extend(check_engine.check_system_layout(repo_root))
        except Exception:
            pass

        # companion-bugs Order 02 (55gam-fin80 E-02): warn when a companion-mode target repository
        # holds a stray target-local .aw/records directory, file, or symlink (live or broken).
        try:
            ctx = project_context.resolve_project_context(target_repo=str(repo_root))
            if ctx.records_backend == "companion":
                stray_records = repo_root / ".aw" / "records"
                if stray_records.exists() or stray_records.is_symlink():
                    res.drift.append(
                        core.Drift(
                            ".aw/records",
                            "doctor.companion-stray-target-records",
                            "stray target-local .aw/records exists in a companion-mode repository; "
                            "move any files to `aw path records` and remove target-local .aw/records",
                            severity="warning",
                        )
                    )
        except Exception:
            pass

        # comploader Order 01 (76hej-wix53 E-03): check completion-loader health for installed drop-ins.
        try:
            comp_checks, comp_drifts = probe_completion_loaders()
            res.completion_checks = comp_checks
            res.drift.extend(comp_drifts)
        except Exception:
            pass

        # install-id10 Order 02 (18roc-cif11 E-01): inspect artifact_ids.issuance_mode for
        # metadata-v2 repositories and surface a non-failing advisory when omitted or malformed.
        # Kept strictly on EnvironmentProbeResult (never appended to res.drift) so healthy
        # existing repositories continue to exit 0 with status "clean" and run_doctor == [].
        try:
            from agent_workflows import config as _config
            from agent_workflows.migrations import chain as _mig_chain

            meta_schema = _mig_chain.read_metadata_schema(repo_root)
            if meta_schema is not None and meta_schema >= 2:
                proj_path = _mig_chain._resolve_project_json(repo_root)
                raw_proj = json.loads(proj_path.read_text(encoding="utf-8"))
                if isinstance(raw_proj, dict):
                    has_key = _config.ARTIFACT_IDS_POLICY_KEY in raw_proj
                    section = raw_proj.get(_config.ARTIFACT_IDS_POLICY_KEY)
                    if not has_key or section is None:
                        res.artifact_id_issuance_mode = (
                            _config.ARTIFACT_ID_ISSUANCE_MODE_DEFAULT
                        )
                        res.artifact_id_issuance_source = "absent"
                        res.artifact_id_advisory = (
                            "project.json omits artifact_ids.issuance_mode and defaults "
                            "to legacy id6; run 'aw migrate artifact-ids' to preview "
                            "opting into human-scannable id10."
                        )
                    elif not isinstance(section, dict):
                        res.artifact_id_issuance_mode = (
                            _config.ARTIFACT_ID_ISSUANCE_MODE_DEFAULT
                        )
                        res.artifact_id_issuance_source = "malformed"
                        res.artifact_id_advisory = (
                            "artifact_ids in project.json is malformed (expected a JSON "
                            "object) and falls back to id6; repair project.json or run "
                            "'aw migrate artifact-ids' to preview enabling id10."
                        )
                    else:
                        raw_mode = section.get("issuance_mode")
                        if raw_mode is None:
                            res.artifact_id_issuance_mode = (
                                _config.ARTIFACT_ID_ISSUANCE_MODE_DEFAULT
                            )
                            res.artifact_id_issuance_source = "absent"
                            res.artifact_id_advisory = (
                                "project.json omits artifact_ids.issuance_mode and defaults "
                                "to legacy id6; run 'aw migrate artifact-ids' to preview "
                                "opting into human-scannable id10."
                            )
                        elif (
                            isinstance(raw_mode, str)
                            and raw_mode in _config.ARTIFACT_ID_ISSUANCE_MODES
                        ):
                            res.artifact_id_issuance_mode = raw_mode
                            res.artifact_id_issuance_source = "explicit"
                            res.artifact_id_advisory = None
                        else:
                            res.artifact_id_issuance_mode = (
                                _config.ARTIFACT_ID_ISSUANCE_MODE_DEFAULT
                            )
                            res.artifact_id_issuance_source = "malformed"
                            res.artifact_id_advisory = (
                                "artifact_ids.issuance_mode in project.json is malformed "
                                "and falls back to id6; repair project.json or run "
                                "'aw migrate artifact-ids' to preview enabling id10."
                            )
        except Exception:
            pass

        # Setup needed
        res.setup_needed = attention_mod.setup_needed(repo_root)
        if res.setup_needed:
            res.drift.append(
                core.Drift(
                    "<setup>",
                    "doctor.setup-needed",
                    "initial setup-repo action is open and repo is unconfigured",
                )
            )
    except Exception as exc:
        res.drift.append(core.Drift("<version>", "doctor.probe-failed", str(exc)[:120]))
    return res


def probe_attention(repo_root: Path) -> AttentionProbeResult:
    """Inspect cross-tree attention board validity and release gates."""
    res = AttentionProbeResult()
    try:
        items, drift = attention_mod.scan(repo_root)
        res.total_items = len(items)
        res.drift = list(drift)
        for it in items:
            res.by_class[it.attention_class] = (
                res.by_class.get(it.attention_class, 0) + 1
            )
        res.release_blockers = [
            it.path for it in attention_mod.release_blockers(items, repo_root)
        ]
        try:
            from agent_workflows import releases

            act = releases.load_active_release(repo_root)
            if act:
                res.active_release = f"{act.id6} ({act.version})"
        except Exception:
            pass
    except Exception as exc:
        res.drift.append(
            core.Drift("<attention>", "doctor.probe-failed", str(exc)[:120])
        )
    return res


def probe_artifacts(
    repo_root: Path,
    include_untracked: bool = False,
    include_executed: bool = False,
) -> ArtifactsProbeResult:
    """Inspect artifact schema conformity, frontmatter contracts, index reference integrity,
    and set-id collisions across all artifact types. By default excludes untracked/ directories
    and classifies executed/ non-conformances as historical warnings rather than errors."""
    res = ArtifactsProbeResult()
    try:
        from agent_workflows import artifact_types as at

        for t in at.ARTIFACT_TYPES:
            all_files = list(
                check_engine._iter_type_files(
                    repo_root,
                    t,
                    include_untracked=include_untracked,
                    include_retired=True,
                )
            )
            if not include_untracked:
                filtered_files = [p for p in all_files if "untracked" not in p.parts]
                res.untracked_skipped += len(all_files) - len(filtered_files)
            else:
                filtered_files = all_files

            res.type_counts[t] = len(filtered_files)
            if t in check_engine.SUPPORTED:
                tdrift = check_engine.check_type(
                    repo_root,
                    t,
                    include_untracked=include_untracked,
                    include_retired=True,
                )
                if tdrift:
                    for d in tdrift:
                        loc = _normalize_rel_path(d.location, repo_root)

                        # Exclude untracked/ items if requested
                        if not include_untracked and "untracked" in loc.split("/"):
                            continue

                        drift_item = core.Drift(loc, d.rule, d.detail)
                        # Categorize executed/ artifacts as warnings unless strict
                        if not include_executed and "executed" in loc.split("/"):
                            res.executed_warnings.append(drift_item)
                        else:
                            res.type_drift.setdefault(t, []).append(drift_item)
                            res.all_drift.append(drift_item)

        # Global setid collisions across types, PLUS the proclint 14mem-zos95 COMMIT-SCOPED untooled-status
        # detector (a fast no-op unless a plan `- Status:` change is staged). Both are cross-tree /
        # commit-wide rules keyed off git state rather than a single record file.
        #
        # COLLISION POPULATION PARITY (collpop 79zef-men57).
        # Both surfaces (aw check and aw doctor) now agree on the collision population:
        # (1) Identity rules (check.id6-collision and check.id6-identity-slot) are terminal-inclusive
        # and are NEVER demoted into executed_warnings on either surface, because an identity collision
        # with a terminal artifact is a real error that breaks cross-tree handles (e.g. aw find).
        # (2) The setid collision rule follows aw check's default (include_retired=False) and widens
        # under -a / --include-executed (passing include_retired=include_executed), matching aw check --all.
        # (3) PRECONDITION: check_engine.check_collisions making the identity-slot pass terminal-inclusive
        # (79zef-men57 E-03) is a strict correctness precondition for passing include_retired=include_executed
        # here. Without E-03, passing include_retired=False to check_collisions when include_executed is
        # False would silently zero out doctor's identity-slot findings (dropping 3 true positives on the
        # live tree to 0). Pinned by tests/test_collision_population_parity.py.
        collisions = list(
            check_engine.check_collisions(
                repo_root,
                include_untracked=include_untracked,
                include_retired=include_executed,
            )
        )
        try:
            collisions.extend(check_engine.check_status_untooled(repo_root))
        except Exception:
            pass
        try:
            collisions.extend(
                check_engine.check_staged_illegal_backlog_transition(repo_root)
            )
        except Exception:
            pass
        if collisions:
            for d in collisions:
                loc = _normalize_rel_path(d.location, repo_root)

                if not include_untracked and "untracked" in loc.split("/"):
                    continue

                drift_item = core.Drift(loc, d.rule, d.detail)
                # Identity collisions are never demoted into executed_warnings (collpop 79zef-men57)
                if (
                    not include_executed
                    and "executed" in loc.split("/")
                    and d.rule not in ("check.id6-collision", "check.id6-identity-slot")
                ):
                    res.executed_warnings.append(drift_item)
                else:
                    res.all_drift.append(drift_item)
        # IPD 64bof-puw74 E-04: the SHARED artifact location/status audit, so `aw doctor` can see the
        # drift `aw runs` could already see. See `probe_artifact_audit` for the route choice and why
        # these findings are advisory.
        res.audit_advisories = probe_artifact_audit(
            repo_root, include_untracked=include_untracked
        )
        res.all_drift.extend(res.audit_advisories)
    except Exception as exc:
        res.all_drift.append(
            core.Drift("<artifacts>", "doctor.probe-failed", str(exc)[:120])
        )
    return res


def probe_artifact_audit(
    repo_root: Path, include_untracked: bool = False
) -> List[core.Drift]:
    """Artifact location-versus-status drift, through the ONE shared audit (`artifact_audit`).

    THIS IS THE TRACKED-ONLY ROUTE (IPD 64bof-puw74 E-04 route (b)), chosen deliberately over giving
    `aw doctor` a run-record reader. THE ARGUMENT, since the plan required the choice to be recorded
    with its cost: the run-shaped audit's expected status comes from a RUN's recorded step status, and
    run records live under `.aw/records/runs/`, which is GITIGNORED, box-local, and absent from a
    fresh clone and from every isolated lane worktree the runner allocates by default (measured: this
    lane has no `.aw/records/runs/` at all, while the primary checkout has 151 run dirs). `doctor.py`
    reads no run records anywhere else, and OQ-03 accepts that same coupling objection as decisive
    against an `aw check` rule; it is no less decisive here, because `aw doctor` is equally a
    TRACKED-RECORD sweeper (every one of its other probes reads tracked state). Route (a) would have
    made this rule report nothing in exactly the environments where it runs most often. THE COST OF
    (b), stated plainly: a genuine run-versus-tree discrepancy that only a run record can reveal
    stays visible only in `aw runs`. That is the honest trade, and it is why the SHARED module still
    owns the run-shaped predicate for `aw runs` to use.

    WHAT THIS ADDS OVER THE SHIPPED `IPD-M105`, which the plan required stating because (b) risks
    duplicating a working rule: `IPD-M105` (`ipd_schema._check_path_status`) covers only ONE
    DIRECTION. Measured 2026-09-13: a plan in `pending/` declaring `- Status: executed` does yield
    `IPD-M105`, but the same file in `executed/` declaring `- Status: superseded` returns disposition
    `legacy/not evaluated` with ZERO diagnostics, because `ipd_lint.lint_file` exempts the whole
    terminal tree. This probe covers exactly that complement (a record in a terminal directory whose
    own status names a different disposition) and deliberately declines the `pending/` direction
    `IPD-M105` owns, so the two compose rather than overlap. It also spans EVERY artifact type, while
    `IPD-M105` is plans-only.

    ADVISORY (`info`) SEVERITY, FROM A MEASURED COUNT (OQ-02): the sweep finds ZERO findings across
    all 1202 records of the live tree at authoring time, so nothing is being suppressed, but the
    corpus has never been swept for this property and a rule that errors on day one against an
    unswept corpus is how a check gets disabled rather than fixed. `core.drift_exit_code` treats
    `info` as non-failing, so introducing this cannot change `aw doctor`'s exit code. Promoting it
    later is available once the corpus has been swept deliberately.

    FAILS SAFE in the direction `check_engine._receipt_is_live` establishes: anything that could
    describe work in progress produces no finding. See `artifact_audit.audit_tracked_artifact` for
    the exact skip list.
    """
    from agent_workflows import artifact_audit, selectors

    out: List[core.Drift] = []
    for record_type in artifact_audit.TYPE_PRECEDENCE:
        try:
            paths = list(selectors._iter_paths(repo_root, record_type))
        except Exception:
            continue
        for p in paths:
            if not include_untracked and "untracked" in p.parts:
                continue
            try:
                audit = artifact_audit.audit_tracked_artifact(repo_root, p)
            except Exception:
                continue
            if audit is None:
                continue
            try:
                loc = str(p.relative_to(repo_root))
            except ValueError:
                loc = str(p)
            out.append(
                core.Drift(
                    loc,
                    "doctor.artifact-status-location-drift",
                    f"declared Status: {audit.run_status} expects {audit.expected_dir}/ "
                    f"but the record is in {audit.actual_dir}/",
                    severity="info",
                )
            )
    out.sort(key=lambda d: (d.location, d.rule))
    return out


def probe_sanitizer(repo_root: Path) -> SanitizerProbeResult:
    """Scan tracked working tree for maintainer or machine identifying leaks."""
    res = SanitizerProbeResult()
    if leak_sanitizer.is_local_leaks_muted(repo_root):
        res.muted = True
        return res
    try:
        findings, count = leak_sanitizer.scan_working_tree_counted(repo_root)
        res.findings = findings
        res.scanned_files = count
    except Exception as exc:
        res.drift.append(
            core.Drift("<sanitizer>", "doctor.probe-failed", str(exc)[:120])
        )
        return res
    for f in findings:
        # Exit-neutral: Drift.severity defaults to "" which fails drift_exit_code;
        # setting canonical 'error' or 'warning' keeps exit code at 1 (never map to 'info').
        sev = _canonical_sanitizer_severity(getattr(f, "severity", "error"))
        res.drift.append(
            core.Drift(
                f.location,
                f"doctor.leak-{f.rule}",
                f"{sev}: {f.snippet[:120]}",
                severity=sev,
            )
        )
    return res


# --------------------------------------------------------------------------------------
# Installed doc reference probe (25buy-sen69 E-04)
# --------------------------------------------------------------------------------------

_FENCE_RE = re.compile(r"^([ \t]*)(`{3,}|~{3,})(.*)$")


def _fence_step(raw: str, fence_char: str, fence_len: int) -> Tuple[str, int, bool]:
    """Advance fenced code block state by one line, supporting list-indented fences.

    Matches ``agent_workflows/citation_resolver.py::_fence_step``: recognizes fenced
    code blocks at any leading indentation, refuses to open a backtick fence when
    the info string contains another backtick (CommonMark 0.31.2 Section 4.5), and
    closes only on a matching fence of at least ``fence_len`` characters followed
    solely by whitespace.
    """
    m = _FENCE_RE.match(raw)
    if not m:
        return fence_char, fence_len, False
    run = m.group(2)
    rest = m.group(3)
    if not fence_char:
        if run[0] == "`" and "`" in rest:
            return "", 0, False
        return run[0], len(run), True
    if run[0] == fence_char and len(run) >= fence_len and rest.strip() == "":
        return "", 0, True
    return fence_char, fence_len, False


def extract_inline_code_spans(content: str) -> List[str]:
    """Extract CommonMark 0.31.2 inline code spans from Markdown text.

    Skips fenced code blocks (Section 4.5, including list-indented fences) and
    splits prose into paragraphs on blank lines. Inside each paragraph, honors
    ``\\\\`` and ``\\``` backslash escapes outside code spans (Section 2.4),
    matches opening and closing backtick runs of exact equal length with no
    backslash escaping inside candidate spans (Section 6.1), and records
    unmatched run lengths per paragraph so unmatched openers stay literal text
    in linear time without inverting subsequent spans. For each matched span,
    converts embedded line endings to single spaces and strips one leading and
    one trailing ASCII space when the span has length at least 2, begins and
    ends with ``" "``, and is not all spaces.
    """
    paragraphs: List[str] = []
    para_lines: List[str] = []
    fence_char = ""
    fence_len = 0

    for line in content.splitlines():
        if "`" in line or "~" in line:
            fence_char, fence_len, is_delim = _fence_step(line, fence_char, fence_len)
            if is_delim:
                if para_lines:
                    paragraphs.append("\n".join(para_lines))
                    para_lines = []
                continue
        if fence_char:
            continue
        if line.strip() == "":
            if para_lines:
                paragraphs.append("\n".join(para_lines))
                para_lines = []
            continue
        para_lines.append(line)

    if para_lines:
        paragraphs.append("\n".join(para_lines))

    spans: List[str] = []
    for para in paragraphs:
        i = 0
        n = len(para)
        unmatched_lengths: Set[int] = set()
        while i < n:
            ch = para[i]
            if ch == "\\" and i + 1 < n and para[i + 1] in ("\\", "`"):
                i += 2
                continue
            if ch != "`":
                i += 1
                continue

            j = i + 1
            while j < n and para[j] == "`":
                j += 1
            run_len = j - i

            if run_len in unmatched_lengths:
                i = j
                continue

            k = j
            close_start = -1
            close_end = -1
            while k < n:
                idx = para.find("`", k)
                if idx == -1:
                    break
                m = idx + 1
                while m < n and para[m] == "`":
                    m += 1
                if m - idx == run_len:
                    close_start = idx
                    close_end = m
                    break
                k = m

            if close_start == -1:
                unmatched_lengths.add(run_len)
                i = j
                continue

            raw = para[j:close_start]
            raw = raw.replace("\r\n", " ").replace("\n", " ").replace("\r", " ")
            if (
                len(raw) >= 2
                and raw[0] == " "
                and raw[-1] == " "
                and raw.strip(" ") != ""
            ):
                raw = raw[1:-1]
            spans.append(raw)
            i = close_end

    return spans


_KNOWN_ROOTS = (".aw/", ".agents/", ".opencode/", ".claude/")
_KNOWN_EXTENSIONS = (".md", ".py", ".toml", ".json", ".yaml", ".yml")
_DANGLING_REF_ALLOWLIST = {
    # Generated metadata cache and runtime state created on demand under gitignored .aw/state/
    ".aw/state/",
    ".aw/state/index.db",
    ".aw/state/local-inputs-staged.json",
    ".aw/state/set-baselines-promoted.json",
    ".aw/state/set-baselines-staged.json",
    # Deprecated work surface cited in AGENTS.md as an explicitly untracked surface
    "TODO.md",
    # Optional project contribution guidelines referenced in plans README
    "CONTRIBUTING.md",
    # Lazily created research models configuration referenced in research README
    ".aw/config/research-models.toml",
    # Gitignored external drop zone used by aw adopt
    ".aw/inbox/",
    # Gitignored runtime workflow artifacts and untracked local lanes absent in clean worktrees
    ".aw/workflow-artifacts/",
    ".aw/records/prompts/untracked/",
    ".aw/records/comms/untracked/inbox/",
}


def _is_path_candidate(token: str) -> bool:
    """Return True if token extracted from backticks is a candidate relative path or installed root.

    Candidate rule (25buy-sen69 E-04):
    A backticked span is a path candidate iff it contains no whitespace, '<', '*', '...', '!', '@',
    does not start with '/' (slash commands) or '-' (naming suffixes/options), and either starts with
    a known install root (.aw/, .agents/, .opencode/, .claude/) or matches a relative file shape with
    a supported extension (.md, .py, .toml, .json, .yaml, .yml) where the filename does not start with '.'.
    """
    if any(c in token for c in (" ", "\t", "\n", "\r", "<", "*", "!", "@")):
        return False
    if "..." in token or token.startswith("/") or token.startswith("-"):
        return False
    if any(token.startswith(root) for root in _KNOWN_ROOTS):
        return True
    p = Path(token)
    if not p.name.startswith(".") and p.suffix.lower() in _KNOWN_EXTENSIONS:
        return True
    return False


def _map_aw_to_legacy(tok: str) -> Optional[str]:
    """Map canonical .aw/ path reference to legacy .agents/ layout equivalent."""
    m = {
        ".aw/system/workflows/index.md": ".agents/workflows/index.md",
        ".aw/system/workflows/": ".agents/workflows/",
        ".aw/records/plans/": ".agents/plans/",
        ".aw/records/prompts/": ".agents/prompts/",
        ".aw/records/prompts/pending/": ".agents/prompts/pending/",
        ".aw/records/prompt-library/": ".agents/docs/prompts/",
        ".aw/records/research/README.md": ".agents/docs/research/README.md",
        ".aw/records/prompts/untracked/": ".agents/prompts/untracked/",
        ".aw/records/": ".agents/",
        ".aw/.gitignore": ".gitignore",
        ".aw/config/project.json": ".agents/workflows/index.md",
        ".aw/inbox/": ".agents/inbox/",
    }
    return m.get(tok)


def _is_aw_records_reference(tok: str) -> bool:
    """Return True if ``tok`` references the logical ``.aw/records`` tree."""
    norm = tok.replace("\\", "/")
    while norm.startswith("./"):
        norm = norm[2:]
    return norm in (".aw/records", ".aw/records/") or norm.startswith(".aw/records/")


def _resolve_records_token(records_root: Path, tok: str) -> Optional[Path]:
    """Map ``.aw/records`` or ``.aw/records/<rest>`` onto ``records_root`` with strict containment."""
    norm = tok.replace("\\", "/")
    while norm.startswith("./"):
        norm = norm[2:]
    if norm in (".aw/records", ".aw/records/"):
        rest = ""
    elif norm.startswith(".aw/records/"):
        rest = norm[len(".aw/records/") :]
    else:
        return None
    if ".." in PurePosixPath(rest).parts:
        return None
    try:
        base_resolved = records_root.resolve()
        candidate = (base_resolved / rest).resolve() if rest else base_resolved
        candidate.relative_to(base_resolved)
        return candidate
    except (ValueError, OSError):
        return None


def _extract_dangling_references(
    repo_root: Path,
    file_path: Path,
    content: str,
    layout: str,
    records_root: Optional[Path] = None,
) -> List[core.Drift]:
    findings: List[core.Drift] = []
    seen_tokens: Set[str] = set()
    try:
        rel_loc = file_path.relative_to(repo_root).as_posix()
    except ValueError:
        rel_loc = ""
        if records_root is not None:
            try:
                sub = file_path.resolve().relative_to(records_root.resolve())
                rel_loc = (Path(".aw") / "records" / sub).as_posix()
            except (ValueError, OSError):
                rel_loc = ""
        if not rel_loc:
            rel_loc = core.repo_relative_posix(file_path, repo_root)

    for tok in extract_inline_code_spans(content):
        if tok in seen_tokens:
            continue
        seen_tokens.add(tok)
        if not _is_path_candidate(tok):
            continue
        if tok in _DANGLING_REF_ALLOWLIST or Path(tok).name in _DANGLING_REF_ALLOWLIST:
            continue
        if records_root is not None and _is_aw_records_reference(tok):
            mapped = _resolve_records_token(records_root, tok)
            exists = mapped is not None and mapped.exists()
        else:
            exists = (repo_root / tok).exists() or (file_path.parent / tok).exists()
        if not exists and layout == "legacy":
            leg = _map_aw_to_legacy(tok)
            if leg and (
                (repo_root / leg).exists() or (file_path.parent / leg).exists()
            ):
                exists = True
        if not exists:
            findings.append(
                core.Drift(
                    rel_loc,
                    "doctor.dangling-doc-reference",
                    tok,
                    severity="info",
                )
            )
    return findings


def probe_installed_doc_references(repo_root: Path) -> List[core.Drift]:
    """Inspect installed agent docs for backticked paths that dangle.

    Scan set (25buy-sen69 E-04):
    - managed region of target's AGENTS.md (from <!-- aw:block --> to <!-- /aw:block -->)
    - every .aw/records/**/README.md (legacy: .agents/**/README.md outside workflows/ and skills/)
    - .aw/inbox/README.md when present
    """
    layout = engine.resolve_target_layout(repo_root)
    findings: List[core.Drift] = []

    records_root: Optional[Path] = None
    try:
        ctx = project_context.resolve_project_context(target_repo=str(repo_root))
        rec_val = ctx.logical_roots.get("records")
        if rec_val:
            records_root = Path(rec_val)
    except Exception:
        records_root = None
    if records_root is None:
        records_root = project_context.project_records_dir(repo_root)

    # 1. AGENTS.md managed block
    agents_path = repo_root / "AGENTS.md"
    if agents_path.is_file():
        try:
            agents_text = agents_path.read_text(encoding="utf-8")
            parsed = engine.parse_aw_block(agents_text)
            if parsed.found and not parsed.ambiguous:
                open_m = re.search(r"<!--\s*aw:block\s*-->", agents_text)
                close_m = re.search(r"<!--\s*/aw:block\s*-->", agents_text)
                if open_m:
                    start_pos = open_m.end()
                    end_pos = close_m.start() if close_m else len(agents_text)
                    managed_content = agents_text[start_pos:end_pos]
                else:
                    managed_content = "\n".join(s.body for s in parsed.sections)
                findings.extend(
                    _extract_dangling_references(
                        repo_root,
                        agents_path,
                        managed_content,
                        layout,
                        records_root=records_root,
                    )
                )
        except OSError:
            pass

    # 2. Records READMEs
    readme_paths: List[Path] = []
    if layout == "aw":
        records_dir = project_context.project_records_dir(repo_root)
        if records_dir.is_dir():
            readme_paths.extend(records_dir.glob("**/README.md"))
        inbox_readme = repo_root / ".aw" / "inbox" / "README.md"
        if inbox_readme.is_file():
            readme_paths.append(inbox_readme)
    else:
        agents_dir = repo_root / ".agents"
        if agents_dir.is_dir():
            for p in sorted(agents_dir.rglob("README.md")):
                if "workflows" not in p.parts and "skills" not in p.parts:
                    readme_paths.append(p)

    for r_path in readme_paths:
        try:
            content = r_path.read_text(encoding="utf-8")
            findings.extend(
                _extract_dangling_references(
                    repo_root,
                    r_path,
                    content,
                    layout,
                    records_root=records_root,
                )
            )
        except OSError:
            pass

    findings.sort(key=lambda d: (d.location, d.rule, d.detail))
    return findings


_INDEX_BOILERPLATE_RE = re.compile(r"\b(INDEX\.md|INDEX\.json|STATUS\.md)\b")
_INDEX_NEGATION_PHRASES: Tuple[str, ...] = (
    "no command writes",
    "retired",
    "gone",
    "removed",
    "not written",
    "deleted",
)
_LEGACY_NAMING_EXCEPTION_PHRASES: Tuple[str, ...] = (
    "legacy",
    "pre-cutover",
    "grandfathered",
    "still read",
    "converted",
)
_WORKFLOW_HISTORY_NEGATION_PHRASES: Tuple[str, ...] = (
    "no ## workflow history",
    "no `## workflow history`",
    "removed",
    "retired",
    "replaced",
    "replacing",
    "legacy",
)
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")


def _resolve_records_root_for_docs(repo_root: Path) -> Path:
    """Resolve the active records root matching probe_installed_doc_references."""
    records_root: Optional[Path] = None
    try:
        ctx = project_context.resolve_project_context(target_repo=str(repo_root))
        rec_val = ctx.logical_roots.get("records")
        if rec_val:
            records_root = Path(rec_val)
    except Exception:
        records_root = None
    if records_root is None:
        records_root = project_context.project_records_dir(repo_root)
    return records_root


def _resolve_scaffold_readme_path(
    repo_root: Path, records_root: Path, rel_path: str
) -> Path:
    """Resolve a scaffold README spec path onto disk, honoring companion records roots."""
    if rel_path.startswith(".aw/records/"):
        sub = rel_path[len(".aw/records/") :]
        return records_root / sub
    return repo_root / rel_path


def _extract_legacy_agents_references(content: str, layout: str) -> List[str]:
    """Return sorted inline-code tokens referencing retired .agents/ paths in an .aw/ repo."""
    if layout != "aw":
        return []
    found: Set[str] = set()
    for tok in extract_inline_code_spans(content):
        if not tok.startswith(".agents/"):
            continue
        if tok == ".agents/skills" or tok.startswith(".agents/skills/"):
            continue
        found.add(tok)
    return sorted(found)


def _extract_boilerplate_signals(content: str, expected_text: str) -> List[str]:
    """Return affirmative legacy stock boilerplate signals outside fenced code blocks."""
    expected_lines: Set[str] = {
        line.strip() for line in expected_text.splitlines() if line.strip()
    }
    expected_sentences: Set[str] = set()
    exp_para: List[str] = []

    def _flush_expected() -> None:
        if not exp_para:
            return
        for s in _SENTENCE_SPLIT_RE.split(" ".join(exp_para)):
            norm = " ".join(s.split())
            if norm:
                expected_sentences.add(norm)
        exp_para.clear()

    exp_fc = ""
    exp_fl = 0
    for raw in expected_text.splitlines():
        if "`" in raw or "~" in raw:
            exp_fc, exp_fl, is_delim = _fence_step(raw, exp_fc, exp_fl)
            if is_delim:
                _flush_expected()
                continue
        if exp_fc:
            continue
        st = raw.strip()
        if not st:
            _flush_expected()
            continue
        if st.startswith("#"):
            _flush_expected()
            expected_sentences.add(" ".join(st.split()))
            continue
        if st.startswith(("- ", "* ")):
            _flush_expected()
            exp_para.append(st)
            continue
        exp_para.append(st)
    _flush_expected()

    signals: List[str] = []
    seen: Set[str] = set()

    def _add(sig: str) -> None:
        if sig not in seen:
            seen.add(sig)
            signals.append(sig)

    def _inspect_unit(unit: str) -> None:
        for sentence in _SENTENCE_SPLIT_RE.split(unit):
            seg = sentence.strip()
            if not seg:
                continue
            if seg in expected_lines or " ".join(seg.split()) in expected_sentences:
                continue
            lower = seg.lower()

            if not any(neg in lower for neg in _INDEX_NEGATION_PHRASES):
                for match in _INDEX_BOILERPLATE_RE.finditer(seg):
                    _add(f"generated-index:{match.group(1)}")

            if ".aw/records/docs/" in seg:
                _add("retired-prefix:.aw/records/docs/")

            if (
                "YYYYMMDD-HHMM-NN-" in seg
                and "YYYYMMDD-<setid>-NN-<id6>-<slug>" not in seg
                and not any(exc in lower for exc in _LEGACY_NAMING_EXCEPTION_PHRASES)
            ):
                _add("legacy-naming:YYYYMMDD-HHMM-NN-")

            if "## Workflow history" in seg and not any(
                neg in lower for neg in _WORKFLOW_HISTORY_NEGATION_PHRASES
            ):
                _add("retired-section:## Workflow history")

    fence_char = ""
    fence_len = 0
    para_lines: List[Tuple[str, bool]] = []

    def _flush() -> None:
        if not para_lines:
            return
        if any(not is_exp for _line, is_exp in para_lines):
            _inspect_unit(" ".join(line for line, _is_exp in para_lines))
        para_lines.clear()

    for raw in content.splitlines():
        if "`" in raw or "~" in raw:
            fence_char, fence_len, is_delim = _fence_step(raw, fence_char, fence_len)
            if is_delim:
                _flush()
                continue
        if fence_char:
            continue
        stripped = raw.strip()
        if not stripped:
            _flush()
            continue
        is_exp = stripped in expected_lines
        if stripped.startswith("#"):
            _flush()
            if not is_exp:
                _inspect_unit(stripped)
            continue
        if stripped.startswith(("- ", "* ")):
            _flush()
            para_lines.append((stripped, is_exp))
            continue
        para_lines.append((stripped, is_exp))

    _flush()
    return signals


def probe_installed_doc_parity(
    repo_root: Path,
    *,
    source_root: Optional[Path] = None,
) -> Tuple[List[InstalledDocParityEntry], List[core.Drift]]:
    """Classify installed scaffold READMEs into current, known-stale, or user-owned parity state.

    Read-only: inspects on-disk scaffold READMEs against ``engine.iter_scaffold_readme_specs``
    and emits advisory ``info`` findings distinguishing unmodified retired stock READMEs
    (``doctor.doc-stock-outdated``) from customized or legacy-diverged READMEs with active
    drift signals (``doctor.doc-customized-drift``).
    """
    layout = engine.resolve_target_layout(repo_root)
    records_root = _resolve_records_root_for_docs(repo_root)
    try:
        specs = engine.iter_scaffold_readme_specs(
            repo_root, source_root=source_root, target_layout=layout
        )
    except (SystemExit, OSError):
        return [], []

    entries: List[InstalledDocParityEntry] = []
    drifts: List[core.Drift] = []

    for spec in specs:
        file_path = _resolve_scaffold_readme_path(
            repo_root, records_root, spec.rel_path
        )
        if not file_path.is_file():
            continue
        try:
            content = file_path.read_text(encoding="utf-8")
        except OSError:
            continue

        expected_text = spec.expected_bytes.decode("utf-8", errors="replace").replace(
            "\r\n", "\n"
        )
        classification = engine.classify_records_root_readme(
            content, expected_text, spec.retired_hashes
        )

        if classification == "current":
            entries.append(
                InstalledDocParityEntry(
                    path=spec.rel_path,
                    classification="current",
                    template_name=spec.template_name,
                    recommended_action="none",
                )
            )
            continue

        if classification == "known-stale":
            entries.append(
                InstalledDocParityEntry(
                    path=spec.rel_path,
                    classification="known-stale",
                    template_name=spec.template_name,
                    recommended_action="aw install",
                )
            )
            template_label = spec.template_name or "inline comms template"
            drifts.append(
                core.Drift(
                    spec.rel_path,
                    "doctor.doc-stock-outdated",
                    (
                        f"unmodified retired stock README ({template_label}); "
                        "run 'aw install' to upgrade with backup"
                    ),
                    severity="info",
                )
            )
            continue

        dangling_drifts = _extract_dangling_references(
            repo_root,
            file_path,
            content,
            layout,
            records_root=records_root,
        )
        dangling_refs = sorted({d.detail for d in dangling_drifts})
        legacy_refs = _extract_legacy_agents_references(content, layout)
        boilerplate_sigs = _extract_boilerplate_signals(content, expected_text)
        has_drift = bool(dangling_refs or legacy_refs or boilerplate_sigs)

        entries.append(
            InstalledDocParityEntry(
                path=spec.rel_path,
                classification="user-owned",
                template_name=spec.template_name,
                dangling_references=dangling_refs,
                legacy_agents_references=legacy_refs,
                boilerplate_signals=boilerplate_sigs,
                recommended_action="doc-cleanup" if has_drift else "none",
            )
        )
        if has_drift:
            parts: List[str] = []
            if dangling_refs:
                parts.append(f"{len(dangling_refs)} dangling ref(s)")
            if legacy_refs:
                parts.append(f"{len(legacy_refs)} legacy .agents/ ref(s)")
            if boilerplate_sigs:
                parts.append(f"{len(boilerplate_sigs)} outdated boilerplate signal(s)")
            drifts.append(
                core.Drift(
                    spec.rel_path,
                    "doctor.doc-customized-drift",
                    f"customized README has {', '.join(parts)}",
                    severity="info",
                )
            )

    entries.sort(key=lambda e: e.path)
    drifts.sort(key=lambda d: (d.location, d.rule, d.detail))
    return entries, drifts


def _classify_single_scaffold_readme(repo_root: Path, loc: str) -> Optional[str]:
    """Return scaffold README classification for ``loc`` if it matches an on-disk spec, else None."""
    norm_loc = _normalize_rel_path(loc, repo_root)
    if norm_loc == "AGENTS.md" or not norm_loc.endswith("README.md"):
        return None
    try:
        layout = engine.resolve_target_layout(repo_root)
        specs = engine.iter_scaffold_readme_specs(repo_root, target_layout=layout)
    except (SystemExit, OSError):
        return None
    matching_spec = next((s for s in specs if s.rel_path == norm_loc), None)
    if matching_spec is None:
        return None
    records_root = _resolve_records_root_for_docs(repo_root)
    file_path = _resolve_scaffold_readme_path(
        repo_root, records_root, matching_spec.rel_path
    )
    if not file_path.is_file():
        return None
    try:
        content = file_path.read_text(encoding="utf-8")
    except OSError:
        return None
    expected_text = matching_spec.expected_bytes.decode(
        "utf-8", errors="replace"
    ).replace("\r\n", "\n")
    return engine.classify_records_root_readme(
        content, expected_text, matching_spec.retired_hashes
    )


def probe_instruction_budget(
    repo_root: Path,
    cwd: Optional[Path] = None,
    *,
    host: str = "codex",
    home_dir: Optional[Path] = None,
    env: Optional[Mapping[str, str]] = None,
    read_bytes_fn: Optional[Callable[[Path], bytes]] = None,
) -> InstructionBudgetProbeResult:
    """Inspect eligible startup instruction files and truncation exposure (read-only).

    Delegates discovery, byte counting, and host-cap resolution to
    :func:`agent_workflows.instruction_budget.evaluate_instruction_budget`. Emits
    ``warning``-severity drift only when eligible bytes exceed a ``verified`` or
    ``estimated`` host limit (``doctor.instruction-truncation-risk``) or when an
    eligible instruction file cannot be read (``doctor.instruction-file-unreadable``).
    Within-limit, ``disabled``, and ``unknown`` host-cap states emit zero drift.
    Never exposes private instruction prose or unsanitized local home paths.
    """
    effective_home = Path.home() if home_dir is None else Path(home_dir)
    try:
        evaluated = instruction_budget.evaluate_instruction_budget(
            repo_root,
            cwd=cwd,
            host=host,
            home_dir=home_dir,
            env=env,
            read_bytes_fn=read_bytes_fn,
        )
    except Exception as exc:
        sanitized = instruction_budget._sanitize_text(
            str(exc), home_dir=effective_home, repo_root=repo_root
        )
        sanitized = str(agent_schema.redact_home_paths(sanitized))[:120]
        return InstructionBudgetProbeResult(
            host=host.strip().lower() or "unknown",
            drift=[core.Drift("<instructions>", "doctor.probe-failed", sanitized)],
        )

    drifts: List[core.Drift] = []

    for unreadable in evaluated.unreadable_files:
        drifts.append(
            core.Drift(
                location=unreadable.path,
                rule="doctor.instruction-file-unreadable",
                detail=(
                    f"Eligible instruction file {unreadable.path} could not be read "
                    f"({unreadable.error})."
                ),
                severity="warning",
            )
        )

    if evaluated.has_truncation_risk:
        affected = evaluated.first_affected_file or "<instructions>"
        host_label = "Codex" if evaluated.host == "codex" else evaluated.host
        allowance_kind = (
            "configured"
            if evaluated.limit_state == instruction_budget.LIMIT_STATE_VERIFIED
            else "default"
        )
        if len(evaluated.eligible_files) == 1:
            detail = (
                f"{host_label} may omit {evaluated.excess_bytes} bytes from {affected}. "
                f"The file contains {evaluated.total_bytes} bytes. "
                f"AW supplies {evaluated.aw_block_bytes}. "
                f"The {allowance_kind} allowance is {evaluated.effective_limit_bytes}."
            )
        else:
            detail = (
                f"{host_label} may omit {evaluated.excess_bytes} bytes starting at {affected}. "
                f"Eligible instruction files contain {evaluated.total_bytes} bytes "
                f"across {len(evaluated.eligible_files)} files. "
                f"AW supplies {evaluated.aw_block_bytes}. "
                f"The {allowance_kind} allowance is {evaluated.effective_limit_bytes}."
            )
        if evaluated.omitted_later_files:
            omitted_str = ", ".join(evaluated.omitted_later_files)
            detail += f" Omitted later files: {omitted_str}."
        detail += f" (cause: {evaluated.primary_cause})"
        drifts.append(
            core.Drift(
                location=affected,
                rule="doctor.instruction-truncation-risk",
                detail=detail,
                severity="warning",
            )
        )

    return InstructionBudgetProbeResult(
        host=evaluated.host,
        cwd=evaluated.cwd,
        codex_spec_version=evaluated.codex_spec_version,
        eligible_files=[item.to_dict() for item in evaluated.eligible_files],
        unreadable_files=[item.to_dict() for item in evaluated.unreadable_files],
        total_bytes=evaluated.total_bytes,
        aw_block_bytes=evaluated.aw_block_bytes,
        project_owned_bytes=evaluated.project_owned_bytes,
        effective_limit_bytes=evaluated.effective_limit_bytes,
        limit_state=evaluated.limit_state,
        limit_source_note=evaluated.limit_source_note,
        excess_bytes=evaluated.excess_bytes,
        remaining_bytes=evaluated.remaining_bytes,
        first_affected_file=evaluated.first_affected_file,
        omitted_later_files=list(evaluated.omitted_later_files),
        primary_cause=evaluated.primary_cause,
        drift=drifts,
    )


def collect_doctor_report(
    repo_root: Path,
    include_untracked: bool = False,
    include_executed: bool = False,
    term: Optional[T.Term] = None,
    verbose_progress: bool = False,
    check_pypi: bool = False,
    cwd: Optional[Path] = None,
) -> DoctorReport:
    """Run all doctor probes with periodic status updates and assemble the DoctorReport.

    ``check_pypi`` (awpypi) opts into the network PyPI lookup; default off keeps the whole
    report offline and deterministic.
    """
    if verbose_progress and term is not None:
        term.line(
            f"{term.severity_label('info')} Checking environment and framework installation..."
        )
        term.stream.flush()

    env_res = probe_environment(repo_root, check_pypi=check_pypi)

    if verbose_progress and term is not None:
        term.line(
            f"{term.severity_label('info')} Inspecting git working tree and sync status..."
        )
        term.stream.flush()

    git_res = probe_git(repo_root)

    if verbose_progress and term is not None:
        term.line(
            f"{term.severity_label('info')} Scanning cross-tree attention view and release gates..."
        )
        term.stream.flush()

    attn_res = probe_attention(repo_root)

    if verbose_progress and term is not None:
        term.line(
            f"{term.severity_label('info')} Running security and local leak sanitizer..."
        )
        term.stream.flush()

    san_res = probe_sanitizer(repo_root)

    if verbose_progress and term is not None:
        term.line(
            f"{term.severity_label('info')} Validating artifact schema contracts and reference integrity..."
        )
        term.stream.flush()

    art_res = probe_artifacts(
        repo_root,
        include_untracked=include_untracked,
        include_executed=include_executed,
    )

    doc_res = probe_installed_doc_references(repo_root)
    doc_parity_entries, doc_parity_drift = probe_installed_doc_parity(repo_root)

    if verbose_progress and term is not None:
        term.line(
            f"{term.severity_label('info')} Measuring startup instruction byte budget..."
        )
        term.stream.flush()

    try:
        instr_res = probe_instruction_budget(repo_root, cwd=cwd)
    except Exception as exc:
        sanitized = instruction_budget._sanitize_text(
            str(exc), home_dir=Path.home(), repo_root=repo_root
        )
        sanitized = str(agent_schema.redact_home_paths(sanitized))[:120]
        instr_res = InstructionBudgetProbeResult(
            drift=[core.Drift("<instructions>", "doctor.probe-failed", sanitized)]
        )

    if verbose_progress and term is not None:
        term.line("")

    # De-duplicate drift by (location, rule, detail)
    seen = set()
    combined: List[core.Drift] = []
    for d in (
        git_res.drift
        + env_res.drift
        + attn_res.drift
        + art_res.all_drift
        + san_res.drift
        + doc_res
        + doc_parity_drift
        + instr_res.drift
    ):
        key = (d.location, d.rule, d.detail)
        if key not in seen:
            seen.add(key)
            combined.append(d)

    combined.sort(key=lambda d: (d.location, d.rule))
    return DoctorReport(
        repo_root=repo_root,
        git=git_res,
        env=env_res,
        attention=attn_res,
        artifacts=art_res,
        sanitizer=san_res,
        doc_references=doc_res,
        doc_parity=doc_parity_entries,
        all_drift=combined,
        instruction_budget=instr_res,
    )


def run_doctor(
    repo_root: Path,
    include_untracked: bool = False,
    include_executed: bool = False,
) -> List[core.Drift]:
    """Aggregate every check signal into one List[Drift]. Read-only, deterministic (sorted
    by (location, rule)). Composes existing checks; reimplements none; writes nothing."""
    report = collect_doctor_report(
        repo_root,
        include_untracked=include_untracked,
        include_executed=include_executed,
    )
    return report.all_drift


def _version_drift(repo_root: Path) -> List[core.Drift]:
    """Legacy helper for testing version drift isolatedly."""
    return probe_environment(repo_root).drift


_ACTIVE_DIST_INFO_OVERRIDE: Optional[Path] = None


def check_stale_build(
    dist_info_path: Optional[Path] = None,
    *,
    running_version: Optional[str] = None,
) -> Optional[core.Drift]:
    """Detect whether an installed distribution was built from a local git checkout that is ahead.

    Detection (IPD 43pit-joc57 / E-04):
    1. Read the running distribution's direct_url.json from dist_info_path (or the sibling dist-info).
    2. When url is file://<dir>, dir_info.editable is not true, <dir> is a git work tree, and its
       git rev-parse --short=<len of the build sha> HEAD differs from the +g<sha> local segment of
       the running version, report both shas, the commit distance if git rev-list --count
       <build-sha>..HEAD succeeds, and the remedy pip install <dir>.
    3. When the build sha is not an object in <dir>, still warn, omit distance, and say so.
    4. A .d<date> dirty segment in the running version is ignored.
    5. Returns None for editable, registry (no direct_url.json), non-file://, missing directory,
       non-git directory, a version with no +g<sha> segment, or git that fails/times out.
    6. All git calls carry a 5-second timeout and never raise.
    """
    if dist_info_path is None:
        if _ACTIVE_DIST_INFO_OVERRIDE is not None:
            dist_info_path = _ACTIVE_DIST_INFO_OVERRIDE
        else:
            try:
                from agent_workflows._compat import packaged_source_root

                if packaged_source_root() is None:
                    return None
                package_dir = Path(__file__).resolve().parent
                site_packages = package_dir.parent
                candidates = sorted(site_packages.glob("agent_workflows-*.dist-info"))
                if not candidates:
                    candidates = sorted(
                        site_packages.glob("agent-workflows-*.dist-info")
                    )
                for d in candidates:
                    if d.is_dir():
                        dist_info_path = d
                        break
            except Exception:
                return None

    if dist_info_path is None or not dist_info_path.is_dir():
        return None

    direct_url_file = dist_info_path / "direct_url.json"
    if not direct_url_file.is_file():
        return None

    try:
        data = json.loads(direct_url_file.read_text(encoding="utf-8"))
    except Exception:
        return None

    if not isinstance(data, dict):
        return None

    dir_info = data.get("dir_info") or {}
    if dir_info.get("editable"):
        return None

    url = data.get("url")
    if not isinstance(url, str) or not url.startswith("file://"):
        return None

    try:
        parsed = urllib.parse.urlparse(url)
        if parsed.scheme != "file":
            return None
        raw_url_path = (
            f"/{parsed.netloc}{parsed.path}" if parsed.netloc else parsed.path
        )
        dir_str = urllib.request.url2pathname(urllib.parse.unquote(raw_url_path))
        dir_path = Path(dir_str)
        if not dir_path.is_dir():
            return None
        dir_str = dir_path.as_posix()
    except Exception:
        return None

    # Check that dir_path is a git work tree
    try:
        proc = subprocess.run(
            ["git", "rev-parse", "--is-inside-work-tree"],
            cwd=str(dir_path),
            capture_output=True,
            text=True,
            timeout=5.0,
            check=False,
        )
        if proc.returncode != 0 or proc.stdout.strip() != "true":
            return None
    except Exception:
        return None

    # Resolve running version
    if running_version is None:
        try:
            import importlib.metadata

            running_version = importlib.metadata.Distribution.at(
                str(dist_info_path)
            ).version
        except Exception:
            pass
    if running_version is None:
        try:
            from agent_workflows import __version__ as pkg_ver

            running_version = pkg_ver
        except Exception:
            pass

    if not running_version:
        return None

    # Extract +g<sha> (ignoring any subsequent .d<date> dirty suffix)
    build_sha = versioning.extract_git_sha(running_version)
    if not build_sha:
        return None
    sha_len = len(build_sha)

    # Check source checkout HEAD sha
    try:
        proc = subprocess.run(
            ["git", "rev-parse", f"--short={sha_len}", "HEAD"],
            cwd=str(dir_path),
            capture_output=True,
            text=True,
            timeout=5.0,
            check=False,
        )
        if proc.returncode != 0:
            return None
        head_sha = proc.stdout.strip()
    except Exception:
        return None

    if not head_sha or head_sha.lower() == build_sha.lower():
        return None

    # Check commit distance if build_sha is in git history
    distance = None
    sha_in_history = False
    try:
        proc_dist = subprocess.run(
            ["git", "rev-list", "--count", f"{build_sha}..HEAD"],
            cwd=str(dir_path),
            capture_output=True,
            text=True,
            timeout=5.0,
            check=False,
        )
        if proc_dist.returncode == 0:
            distance = int(proc_dist.stdout.strip())
            sha_in_history = True
    except Exception:
        pass

    rebuild_cmd = f"pip install {dir_str}"
    if sha_in_history and distance is not None:
        detail = (
            f"installed build {build_sha} is {distance} commit{'s' if distance != 1 else ''} "
            f"behind source checkout {head_sha} at {dir_str}; rebuild with '{rebuild_cmd}'"
        )
    else:
        detail = (
            f"installed build {build_sha} differs from source checkout {head_sha} at {dir_str} "
            f"(build sha is not an object in {dir_str}); rebuild with '{rebuild_cmd}'"
        )

    return core.Drift(
        "<build>",
        "doctor.stale-build",
        detail,
        recovery=rebuild_cmd,
    )


# --------------------------------------------------------------------------------------
# Human Report Renderer
# --------------------------------------------------------------------------------------


@dataclass
class Remediation:
    """Structured remediation guidance and concrete CLI action for a Drift finding."""

    title: str
    summary_fix: str
    detailed_fix: str
    command: Optional[str] = None
    file_path: Optional[str] = None
    line_number: Optional[int] = None


def _infer_artifact_type(path_str: str) -> Optional[str]:
    """Deterministically infer artifact type from path string or extension."""
    if not path_str:
        return None
    norm = path_str.replace("\\", "/")
    if (
        ".aw/records/plans" in norm
        or ".agents/plans" in norm
        or norm.endswith(".ipd.md")
    ):
        return "plans"
    if (
        ".aw/records/specs" in norm
        or ".agents/specs" in norm
        or norm.endswith(".spec.md")
    ):
        return "specs"
    if (
        ".aw/records/prompts" in norm
        or ".agents/prompts" in norm
        or norm.endswith(".prompt.md")
    ):
        return "prompts"
    if (
        ".aw/records/backlog" in norm
        or ".agents/backlog" in norm
        or norm.endswith(".backlog.md")
    ):
        return "backlog"
    if (
        ".aw/records/research" in norm
        or ".agents/research" in norm
        or norm.endswith(".research.md")
    ):
        return "research"
    if (
        ".aw/records/walkthroughs" in norm
        or ".agents/walkthroughs" in norm
        or norm.endswith(".walkthrough.md")
    ):
        return "walkthroughs"
    if (
        ".aw/records/roadmaps" in norm
        or ".agents/roadmaps" in norm
        or norm.endswith(".roadmap.md")
    ):
        return "roadmaps"
    if (
        ".aw/records/comms" in norm
        or ".agents/comms" in norm
        or norm.endswith(".comms.md")
    ):
        return "comms"
    if (
        ".aw/records/releases" in norm
        or ".agents/releases" in norm
        or norm.endswith(".release.md")
    ):
        return "releases"
    return None


def _normalize_rel_path(loc: str, repo_root: Path) -> str:
    """Normalize a drift location to a clean repo-relative POSIX path."""
    return core.repo_relative_posix(loc, repo_root)


def _extract_record_id6(loc: str, repo_root: Path) -> Optional[str]:
    """Derive an id6 from declared frontmatter or filename identity slot, if present."""
    if not loc or (loc.startswith("<") and loc.endswith(">")):
        return None
    try:
        p = Path(loc)
        target = repo_root / p if not p.is_absolute() else p
        if target.is_file():
            text = target.read_text(encoding="utf-8")
            from agent_workflows import selectors as _sel

            decl = _sel._read_id(text)
            if decl and core.is_valid_artifact_id(decl):
                return decl
    except Exception:
        pass

    fname = Path(loc).name
    from agent_workflows import artifact_naming as _naming

    m = _naming.parse_clustered(fname) or _naming.parse_clustered_prefix(fname)
    if m:
        set_segment = m.group("set")
        if not (len(set_segment) == 4 and set_segment.isdigit()):
            slot = m.group("id6")
            if core.is_valid_artifact_id(slot):
                return slot
    return None


def build_remediation(d: core.Drift, repo_root: Path) -> Remediation:
    """Synthesize a structured Remediation record from a Drift finding."""
    rule = d.rule
    detail = d.detail
    loc = _normalize_rel_path(d.location, repo_root)
    art_type = _infer_artifact_type(loc)

    if "id6-identity-slot" in rule:
        title = "Filename identity-slot id6 is not this file's own identity (D140)"
        return Remediation(
            title=title,
            summary_fix="give this file its own id6 in its filename identity slot and reference the source artifact via a typed frontmatter field (e.g. 'Target-Id: <id6>') per DECISIONS.md D140.",
            detailed_fix=(
                f"this file's identity slot holds another artifact's id6; give {loc} its own newly-minted id6 "
                "and reference the source via a typed frontmatter field (e.g. 'Target-Id: <id6>') per DECISIONS.md D140."
            ),
            command=None,
            file_path=loc,
        )

    if "status-untooled" in rule:
        import re as _re

        title = "Plan status changed without an attributed history entry (looks hand-edited)"
        # Best-effort extraction of the new status word from the detail for a precise command.
        m_status = _re.search(r"changed to '([a-z-]+)'", detail)
        status_word = m_status.group(1) if m_status else "<status>"
        id6 = _extract_record_id6(loc, repo_root) or "<id6>"
        cmd_shape = f"aw ipd set {status_word} {id6}"
        return Remediation(
            title=title,
            summary_fix=(
                f"apply the status change via '{cmd_shape}' so an attributed history entry is appended."
            ),
            detailed_fix=(
                f"the '- Status:' of {loc} changed in this commit with no matching tool-authored "
                f"'## Workflow history' transition line; apply the change directly via '{cmd_shape}' "
                "so an attributed history entry is appended. This is the intermediate-transition sibling of the terminal "
                "'aw ipd finalize' gate; it is a LOCAL commit-scoped detector (--no-verify bypasses the hook)."
            ),
            command=None,
            file_path=loc,
        )

    if "staged-illegal-backlog-transition" in rule:
        import re as _re

        title = "Staged illegal backlog status transition"
        # Best-effort extraction of the new status word from the detail for a precise command.
        m_status = _re.search(r"to '([a-z-]+)'", detail)
        status_word = m_status.group(1) if m_status else "<status>"
        id6 = _extract_record_id6(loc, repo_root)
        if not id6:
            m_id = _re.search(
                rf"item '({core.ARTIFACT_ID_PATTERN})'", detail, _re.ASCII
            )
            id6 = m_id.group(1) if m_id else "<id6>"
        cmd_shape = f"aw backlog set {status_word} {id6}"
        return Remediation(
            title=title,
            summary_fix=(
                f"transition the backlog item via '{cmd_shape}' if allowed, or restore a legal status."
            ),
            detailed_fix=(
                f"the staged backlog status transition of {loc} to '{status_word}' is not permitted; "
                f"apply a legal transition via '{cmd_shape}' (or restore the prior status). "
                "This is a commit-scoped detector enforcing legal backlog status transitions."
            ),
            command=None,
            file_path=loc,
        )

    if "setid-collision" in rule:
        # WORDING CORRECTED by setidfix 42zuv-wuv57 E-06. This used to read "Set ID collision ACROSS
        # artifact records" and "assign a UNIQUE Set ID", which was written when the rule also
        # reported a cross-type setid. It no longer does, and cross-type UNIQUENESS is the very
        # invariant D153 / spec `53kus-woy60` N1 reversed (a setid is a shared cross-type TOPIC label), so
        # that advice now describes a reason the rule cannot report. The surviving finding is one
        # setid carrying two different DESCRIPTIVES inside ONE type, for which the `aw group` command
        # is still the right recovery.
        title = "One Set ID used with two different descriptives in one record type"
        target_type = art_type or "plans"
        id6 = _extract_record_id6(loc, repo_root)
        selector = id6 if id6 else loc
        cmd_shape = (
            f"aw group {target_type} {selector} --set <new-set-id> --rename --apply"
        )
        return Remediation(
            title=title,
            summary_fix=f"regroup with '{cmd_shape}' or align the two descriptives.",
            detailed_fix=(
                f"another record of the SAME type uses this Set ID with a different descriptive; "
                f"run '{cmd_shape}' to regroup this record, or align the two descriptives. Sharing a Set "
                f"ID with a different record type is correct and is not reported."
            ),
            command=None,
            file_path=loc,
        )

    if "summary-unsafe" in rule:
        title = "Summary is not a single bounded control-char-free line"
        return Remediation(
            title=title,
            summary_fix="edit frontmatter '- Summary:' to be a single-line string without control characters or line breaks.",
            detailed_fix=f"edit frontmatter '- Summary:' in {loc} to be a single-line string without control characters or line breaks.",
            command=None,
            file_path=loc,
        )

    if "name-nonconformant" in rule:
        title = "Filename does not match artifact naming grammar"
        target_type = art_type or "plans"
        id6 = _extract_record_id6(loc, repo_root)
        if id6:
            selector = id6
            cmd_shape = (
                f"aw rename {target_type} {selector} --slug <corrected-slug> --apply"
            )
            summary_fix = (
                f"rename with '{cmd_shape}' (choosing a corrected slug is a human decision; "
                "a truncated slug cannot be derived mechanically)."
            )
            detailed_fix = (
                f"the slug in {loc} is nonconformant; choosing a corrected slug is a human decision "
                f"(cannot be derived mechanically). Run '{cmd_shape}' or rename to match "
                "'YYYYMMDD-<setid>-NN-<id6>-<slug>.<type>.md'."
            )
        else:
            selector = loc
            cmd_shape = f"aw rename {target_type} {selector} --to-id6 --apply"
            summary_fix = f"convert to canonical naming via '{cmd_shape}'."
            detailed_fix = (
                f"{loc} does not carry a clustered identity prefix; run '{cmd_shape}' "
                "or rename to match 'YYYYMMDD-<setid>-NN-<id6>-<slug>.<type>.md'."
            )
        return Remediation(
            title=title,
            summary_fix=summary_fix,
            detailed_fix=detailed_fix,
            command=None,
            file_path=loc,
        )

    if "release-sentinel-absent" in rule:
        title = "Release sentinel 'next' does not resolve (no planned release)"
        cmd = "aw releases new --version <X.Y.Z> --summary ... --apply"
        return Remediation(
            title=title,
            summary_fix=f"create planned release record via '{cmd}'.",
            detailed_fix=(
                f"create a new planned release record in {loc} with '{cmd}' "
                "so that the 'next' sentinel resolves to an active release."
            ),
            command=cmd,
            file_path=loc,
        )

    if "release-sentinel-ambiguous" in rule:
        title = "Release sentinel 'next' is ambiguous (multiple planned releases)"
        return Remediation(
            title=title,
            summary_fix="ensure exactly one release record carries '- Status: planned'.",
            detailed_fix=(
                f"{detail}. Inspect the competing records in {loc} and ensure "
                "exactly one release record carries '- Status: planned'."
            ),
            command=None,
            file_path=loc,
        )

    if "blocks-release-dangling" in rule:
        title = "Dangling Blocks-Release reference (target release does not exist)"
        target_type = art_type or "specs"
        if target_type == "plans":
            id6 = _extract_record_id6(loc, repo_root)
            selector = id6 if id6 else loc
            cmd_shape = f"aw ipd set {selector} --blocks-release next"
            summary_fix = f"update '- Blocks-Release:' via '{cmd_shape}'."
            detailed_fix = (
                f"update '- Blocks-Release:' in {loc} to point to an existing planned release "
                f"record or 'next' with '{cmd_shape}'."
            )
        elif target_type in ("backlog", "specs"):
            cmd_shape = f"aw {target_type} set {loc} --status <current-status> --blocks-release next"
            summary_fix = f"update '- Blocks-Release:' via '{cmd_shape}'."
            detailed_fix = (
                f"update '- Blocks-Release:' in {loc} to point to an existing planned release "
                f"record or 'next' with '{cmd_shape}'."
            )
        else:
            summary_fix = (
                "update frontmatter '- Blocks-Release:' to point to an existing planned release "
                "record or 'next'."
            )
            detailed_fix = (
                f"update '- Blocks-Release:' in {loc} to point to an existing planned release "
                f"record or 'next'."
            )
        return Remediation(
            title=title,
            summary_fix=summary_fix,
            detailed_fix=detailed_fix,
            command=None,
            file_path=loc,
        )

    if rule.startswith("doctor.git-dirty"):
        title = "Unstaged git modifications"
        target_str = f" in {loc}" if loc and not loc.startswith("<") else ""
        return Remediation(
            title=title,
            summary_fix="review modifications and commit via 'aw commit' or discard/stash.",
            detailed_fix=(
                f"review modifications{target_str} before staging; commit via 'aw commit' "
                "(the tooled commit path) or discard/stash changes after review."
            ),
            command=None,
            file_path=loc,
        )

    if rule.startswith("doctor.git-untracked"):
        title = "Untracked files in git working tree"
        return Remediation(
            title=title,
            summary_fix="add files to git, add to .gitignore, or use untracked marker (*.untracked.md).",
            detailed_fix=f"add {loc} to git, add to .gitignore, or use untracked marker (*.untracked.md).",
            command=None,
            file_path=loc,
        )

    if rule.startswith("doctor.git-staged"):
        title = "Staged changes pending git commit"
        target_str = f" in {loc}" if loc and not loc.startswith("<") else ""
        return Remediation(
            title=title,
            summary_fix="review staged changes and commit via 'aw commit'.",
            detailed_fix=(
                f"review staged changes{target_str} before committing; commit via 'aw commit' "
                "(the tooled commit path) rather than raw git commit."
            ),
            command=None,
            file_path=loc,
        )

    if rule.startswith("doctor.git-conflict"):
        title = "Unmerged git merge conflicts"
        return Remediation(
            title=title,
            summary_fix="resolve conflict markers in the file and git commit.",
            detailed_fix=f"resolve conflict markers in {loc} and git commit.",
            command=None,
            file_path=loc,
        )

    if rule.startswith("doctor.setup-needed"):
        # setupmarker: the per-repo reminder is cleared by the `/aw-setup-repo` WORKFLOW, not by
        # `aw setup` (the machine-wide install wizard, which never touches the marker). The
        # remediation is a workflow to execute rather than an `aw` subcommand; `command` stays
        # non-None so this keeps its top slot in the resolve_next_actions priority chain (a None
        # command is dropped from raw_actions entirely, which would silently demote setup below
        # leak).
        title = "Initial repository setup pending"
        cmd = "/aw-setup-repo"
        return Remediation(
            title=title,
            summary_fix=cmd,
            detailed_fix=(
                "run the /aw-setup-repo workflow in this repo (or 'read and execute "
                ".aw/system/workflows/setup-repo/setup-repo.md'); it clears the "
                ".aw/setup-repo-needed.md reminder when it completes successfully. "
                "NOT 'aw setup', which is the machine-wide install wizard."
            ),
            command=cmd,
            file_path=None,
        )

    if rule.startswith("doctor.layout-split-brain"):
        title = "Dual framework layout (.aw/ and .agents/) split-brain"
        cmd = "aw migrate-layout"
        return Remediation(
            title=title,
            summary_fix=cmd,
            detailed_fix="run 'aw migrate-layout' to consolidate legacy .agents/ into .aw/.",
            command=cmd,
            file_path=None,
        )

    if rule.startswith("doctor.pypi-update-available"):
        # awpypi: a NEWER RELEASE IS PUBLISHED. This is distinct from doctor.version-* (which
        # compares a repo's installed marker against the running package): here the running
        # PACKAGE itself is behind PyPI, so the remedy is a pip upgrade, followed by
        # `aw install` in each repo to refresh its managed files to the new version.
        title = "A newer agent-workflows release is published on PyPI"
        cmd = "pip install -U agent-workflows"
        return Remediation(
            title=title,
            summary_fix=cmd,
            detailed_fix=(
                "run 'pip install -U agent-workflows' (or 'pipx upgrade agent-workflows') to "
                "upgrade the running package, then 'aw install' in each repo to refresh its "
                "managed files to the new version."
            ),
            command=cmd,
            file_path=None,
        )

    if rule.startswith("doctor.stale-build"):
        title = "Installed build is behind local source checkout"
        cmd = d.recovery if d.recovery else "pip install ."
        return Remediation(
            title=title,
            summary_fix=cmd,
            detailed_fix=(
                f"{detail}. Run '{cmd}' to rebuild and reinstall from the local source checkout."
            ),
            command=cmd,
            file_path=None,
        )

    if rule.startswith("doctor.version-"):
        # A stale/mismatched install is fixed by re-running the INSTALLER in THIS repo (`aw install`
        # with no target acts on the current directory and is idempotent). NOT `aw setup`, which is
        # the machine-wide first-run wizard: it discovers every repo under the configured search
        # roots and offers to install into all of them, which is far wider than the one repo whose
        # version drifted.
        title = "Framework version mismatch or stale installation"
        cmd = "aw install"
        return Remediation(
            title=title,
            summary_fix=cmd,
            detailed_fix=(
                "run 'aw install' in this repo to update its managed files to the current "
                "package version (idempotent; backs up before overwrite)."
            ),
            command=cmd,
            file_path=None,
        )

    if rule.startswith("doctor.leak-"):
        title = "Sensitive token or local leak finding"
        cmd = "aw sanitize --fix"
        return Remediation(
            title=title,
            summary_fix=cmd,
            detailed_fix=f"remove sensitive tokens in {loc} or run 'aw sanitize --fix'.",
            command=cmd,
            file_path=loc,
        )

    if rule == "doctor.completion-loader-inactive":
        title = "Installed shell completion drop-in cannot load"
        cmd = (
            d.recovery
            if (d.recovery and "<" not in d.recovery and ">" not in d.recovery)
            else "aw completion install"
        )
        return Remediation(
            title=title,
            summary_fix=(
                f"run '{cmd}' (or pass '--enable-loader' to append the guarded loader stanza)."
            ),
            detailed_fix=(
                f"{detail}. Run '{cmd}' to inspect the loader remediation snippet, or pass "
                "'--enable-loader' to append the fenced loader stanza to your shell RC file."
            ),
            command=cmd,
            file_path=None,
        )

    if rule == "doctor.companion-stray-target-records":
        title = "Stray target-local .aw/records in companion-mode repository"
        return Remediation(
            title=title,
            summary_fix="move any files from .aw/records to `aw path records` and remove target-local .aw/records.",
            detailed_fix=(
                "this repository uses the companion records backend, so target-local .aw/records "
                "must not exist (it risks leaking private records or shadowing companion records). "
                "Move any needed files to the path printed by 'aw path records' and remove .aw/records."
            ),
            command=None,
            file_path=loc,
        )

    if rule == "doctor.instruction-truncation-risk":
        m_cause = re.search(r"\bcause:\s*(aw_excess|project_owned|combined)\b", detail)
        cause = m_cause.group(1) if m_cause else ""
        target_file = None if (loc.startswith("<") and loc.endswith(">")) else loc
        if cause == instruction_budget.PRIMARY_CAUSE_AW_EXCESS:
            cmd = "aw install"
            return Remediation(
                title="Startup instructions exceed host byte allowance (AW managed block)",
                summary_fix=(
                    "refresh the AW-managed block with 'aw install' or move task-specific "
                    "references out of the startup block."
                ),
                detailed_fix=(
                    "refresh the AW-managed startup block with 'aw install' to install the "
                    "compact block, or move task-specific references out of the startup "
                    "block so project rules fit within the host allowance."
                ),
                command=cmd,
                file_path=target_file,
            )
        if cause == instruction_budget.PRIMARY_CAUSE_COMBINED:
            cmd = "aw install"
            return Remediation(
                title="Startup instructions exceed host byte allowance (AW block and project text)",
                summary_fix=(
                    "refresh the AW-managed block with 'aw install', shorten project-owned "
                    "startup prose or move details to linked docs, or raise project_doc_max_bytes."
                ),
                detailed_fix=(
                    "refresh the AW-managed block with 'aw install', and shorten project-owned "
                    "startup prose or move task-specific guidance into linked documentation. "
                    "If appropriate for your workflow, an operator can also raise the known "
                    "host setting project_doc_max_bytes in Codex config.toml."
                ),
                command=cmd,
                file_path=target_file,
            )
        return Remediation(
            title="Startup instructions exceed host byte allowance (project-owned text)",
            summary_fix=(
                "shorten project-owned startup prose or move task-specific guidance to "
                "linked docs (or raise project_doc_max_bytes if appropriate)."
            ),
            detailed_fix=(
                "shorten project-owned startup prose or move task-specific guidance to "
                "linked documentation so eligible instruction files fit within the host "
                "allowance. If appropriate for your workflow, an operator can also raise "
                "the known host setting project_doc_max_bytes in Codex config.toml."
            ),
            command=None,
            file_path=target_file,
        )

    if rule == "doctor.instruction-file-unreadable":
        target_file = None if (loc.startswith("<") and loc.endswith(">")) else loc
        return Remediation(
            title="Eligible startup instruction file could not be read",
            summary_fix=(
                "check file permissions or UTF-8 readability on the unreadable instruction file."
            ),
            detailed_fix=(
                f"check file permissions, filesystem access, or encoding on {loc} so "
                "startup instruction bytes can be measured accurately."
            ),
            command=None,
            file_path=target_file,
        )

    if rule == "doctor.doc-stock-outdated":
        return Remediation(
            title="Installed stock README is outdated",
            summary_fix="run 'aw install' to upgrade unmodified stock READMEs with backup.",
            detailed_fix=(
                f"{loc} is an unmodified retired stock README; run 'aw install' to upgrade it "
                "with backup while preserving any customized user-owned READMEs."
            ),
            command=None,
            file_path=loc,
        )

    if rule == "doctor.doc-customized-drift":
        return Remediation(
            title="Customized installed README has documentation parity drift",
            summary_fix=(
                "run '/aw-setup-repo docs' or 'aw docs cleanup' to reconcile stale links and "
                "outdated boilerplate while preserving project notes."
            ),
            detailed_fix=(
                f"{loc} is a customized user-owned README with parity drift ({detail}); "
                "run '/aw-setup-repo docs' or 'aw docs cleanup' to preview and reconcile "
                "stale links or outdated boilerplate while preserving repository-specific notes."
            ),
            command=None,
            file_path=loc,
        )

    if "dangling-doc-reference" in rule:
        title = f"Installed documentation references missing path '{detail}'"
        norm_loc = _normalize_rel_path(loc, repo_root)
        if norm_loc == "AGENTS.md":
            return Remediation(
                title=title,
                summary_fix=(
                    f"run 'aw install' to refresh the managed AGENTS.md block or update "
                    f"missing path '{detail}'."
                ),
                detailed_fix=(
                    f"the installed doc {loc} references '{detail}' which does not exist in "
                    "the target repository; run 'aw install' to refresh the managed AGENTS.md "
                    "block or update the reference."
                ),
                command=None,
                file_path=loc,
            )
        parity_cls = _classify_single_scaffold_readme(repo_root, loc)
        if parity_cls == "known-stale":
            return Remediation(
                title=title,
                summary_fix=(
                    f"run 'aw install' to upgrade retired stock README referencing missing path '{detail}'."
                ),
                detailed_fix=(
                    f"the installed doc {loc} is an unmodified retired stock README that "
                    f"references missing path '{detail}'; run 'aw install' to upgrade it with backup."
                ),
                command=None,
                file_path=loc,
            )
        if parity_cls == "user-owned":
            return Remediation(
                title=title,
                summary_fix=(
                    f"run '/aw-setup-repo docs' or 'aw docs cleanup' to reconcile missing path '{detail}'."
                ),
                detailed_fix=(
                    f"the installed doc {loc} is a customized user-owned README that references "
                    f"missing path '{detail}'; run '/aw-setup-repo docs' or 'aw docs cleanup' "
                    "to update stale references while preserving repository-specific notes."
                ),
                command=None,
                file_path=loc,
            )
        return Remediation(
            title=title,
            summary_fix=f"update or remove reference to missing path '{detail}'.",
            detailed_fix=f"the installed doc {loc} references '{detail}' which does not exist in the target repository.",
            command=None,
            file_path=loc,
        )

    title = detail if len(detail) < 60 else rule
    # Prefer the finding's structured recovery command over the generic fallback,
    # treating the if-chain above as an override layer rather than the only source.
    # command stays None: 8 of 22 recovery literals in check_engine carry <placeholder>
    # segments (e.g. <low|medium|high>) that test_remediation_family_guard forbids.
    # Note that command=None does NOT fence the aw check surface: cli._run_check
    # builds next_actions from detailed_fix, so a placeholder-bearing recovery can
    # still appear in a NextAction.command slot there (F-14).
    # In addition, aw doctor summary groups on (title, summary_fix), so path- or
    # id6-interpolating recoveries will fragment summary counts (F-17).
    # The cli._run_check agent-surface overwrite remains open and is carried by 93dey-gan24.
    #
    # docremfall 10kip-rod17: terminal remediation fallback for sentinel vs real-path locations.
    # 1. A sentinel location (<...>) represents a scan or probe condition, not a file, so no
    #    frontmatter or schema remedy may be asserted for it.
    # 2. Setting file_path=None follows the established convention of branch-owning non-file
    #    rules (e.g. doctor.setup-needed, doctor.layout-split-brain, doctor.version-*) rather
    #    than inventing one.
    # 3. The recovery preference is a separate change owned by sibling plan 29ham-tuq73; the two
    #    are orthogonal (F-03 measures 29ham-tuq73 curing 1 of 7 sentinel sites and this curing 6),
    #    and this fallback cleanly composes with 29ham-tuq73.
    # 4. The closed sentinel tuple formerly guarding rglob in _categorize_drift was unreachable
    #    by construction (all sentinels short-circuit on the first branch); its deletion
    #    changed no behavior and the tuple must not be restored as a fix.
    if loc.startswith("<") and loc.endswith(">"):
        return Remediation(
            title=title,
            summary_fix=d.recovery
            if d.recovery
            else f"investigate the condition reported by '{rule}'.",
            detailed_fix=d.recovery
            if d.recovery
            else f"investigate the condition reported by '{rule}'; it concerns {loc} rather than a specific file.",
            command=None,
            file_path=None,
        )

    return Remediation(
        title=title,
        summary_fix=d.recovery
        if d.recovery
        else "inspect artifact frontmatter and schema conformity.",
        detailed_fix=d.recovery
        if d.recovery
        else f"inspect {loc} frontmatter and schema conformity.",
        command=None,
        file_path=loc,
    )


def resolve_next_actions(
    drift_list: List[core.Drift], repo_root: Path
) -> Tuple[Optional[str], List[NextAction]]:
    """Deterministically prioritize primary next command and aggregate all next actions."""
    if not drift_list:
        return None, []

    remediations = [build_remediation(d, repo_root) for d in drift_list]
    raw_actions: List[NextAction] = []
    seen_cmds: Set[str] = set()

    for rem in remediations:
        if rem.command and rem.command not in seen_cmds:
            seen_cmds.add(rem.command)
            raw_actions.append(
                NextAction(command=rem.command, description=rem.summary_fix)
            )

    if not raw_actions:
        return None, []

    # Priority ranking for single primary next command:
    # 1. setup-needed ("/aw-setup-repo", a workflow rather than an `aw` subcommand)
    # 2. layout-split-brain ("aw migrate-layout")
    # 3. leak ("aw sanitize --fix")
    # 4. first actionable command
    primary_cmd: Optional[str] = None
    for action in raw_actions:
        if action.command == "/aw-setup-repo":
            primary_cmd = "/aw-setup-repo"
            break
    if not primary_cmd:
        for action in raw_actions:
            if action.command == "aw migrate-layout":
                primary_cmd = "aw migrate-layout"
                break
    if not primary_cmd:
        for action in raw_actions:
            if action.command == "aw sanitize --fix":
                primary_cmd = "aw sanitize --fix"
                break
    if not primary_cmd:
        primary_cmd = raw_actions[0].command

    # Reorder raw_actions so primary_cmd is first
    ordered_actions: List[NextAction] = []
    for action in raw_actions:
        if action.command == primary_cmd:
            ordered_actions.insert(0, action)
        else:
            ordered_actions.append(action)

    return primary_cmd, ordered_actions


def _categorize_drift(d: core.Drift, repo_root: Path) -> Tuple[str, str, str, str, str]:
    """Categorize a Drift finding into (issue_title, directory, filename, extra_detail, fix_action)."""
    rem = build_remediation(d, repo_root)
    title = rem.title
    fix = rem.detailed_fix
    loc = rem.file_path or d.location

    extra = ""
    if "setid-collision" in d.rule and "conflicts with" in d.detail:
        parts = d.detail.split("conflicts with", 1)
        conflict_target = parts[1].strip()
        try:
            first_tok = conflict_target.split()[0]
            c_path = Path(first_tok)
            if c_path.is_absolute() and c_path.is_relative_to(repo_root):
                rel_c = str(c_path.relative_to(repo_root))
                conflict_target = conflict_target.replace(first_tok, rel_c)
        except Exception:
            pass
        extra = f"conflicts with {conflict_target}"

    p = Path(loc)
    if loc.startswith("<") and loc.endswith(">"):
        dir_str = loc
        fname = loc
    elif p.parent != Path("."):
        dir_str = p.parent.as_posix()
        fname = p.name
    else:
        fname = loc
        found = (
            [
                cand
                for cand in repo_root.rglob(fname)
                if not core.is_ignored_path(cand, repo_root)
            ]
            if not (fname.startswith("<") and fname.endswith(">"))
            else []
        )
        if found:
            try:
                dir_str = found[0].parent.relative_to(repo_root).as_posix()
            except Exception:
                dir_str = "."
        else:
            dir_str = "."

    return title, dir_str, fname, extra, fix


# --------------------------------------------------------------------------------------
# Human Report Renderer
# --------------------------------------------------------------------------------------


def classify_summary_buckets(
    drift: Sequence[core.Drift],
) -> Tuple[int, int, int, int]:
    """Classify drift items into summary line buckets: (git, names, version, other).

    Single shared classifier for render_human_report and inspect_repo (GUIDING_PRINCIPLES P8).
    Exhaustive partition: g + m + v + other == len(drift).
    The dead 'doctor.name' prefix test is removed: no site emits doctor.name* rules;
    name findings arrive under check. (e.g. check.name-nonconformant), caught by check.
    """
    g = 0
    m = 0
    v = 0
    other = 0
    for d in drift:
        rule = d.rule
        if rule.startswith("doctor.git-"):
            g += 1
        elif rule.startswith("check.") or rule.startswith("attention."):
            m += 1
        elif rule.startswith("doctor.version-"):
            v += 1
        else:
            other += 1
    return g, m, v, other


def format_summary_buckets(g: int, m: int, v: int, other: int) -> str:
    """Format the bucket portion of the summary line, rendering 'other' only when nonzero."""
    other_part = f", other: {other}" if other > 0 else ""
    return f"(git: {g}, names: {m}, version: {v}{other_part})"


def render_human_report(report: DoctorReport, term: T.Term) -> str:
    """Render a comprehensive, colorized, beautifully structured health inspection report."""
    lines: List[str] = []
    repo_root = report.repo_root

    header = term.colorize("aw doctor: deep repo inspection", "bold")
    lines.append(f"{header} ({repo_root})")
    lines.append("")

    total_findings = len(report.all_drift)

    # 1. Environment & Framework
    env = report.env
    env_findings = [
        d
        for d in env.drift
        if d.rule.startswith("doctor.version-")
        or d.rule.startswith("doctor.layout-")
        or d.rule == "doctor.companion-stray-target-records"
        or d.rule == "doctor.completion-loader-inactive"
    ]
    env_count_str = f" ({len(env_findings)} finding(s))" if env_findings else ""
    hdr_env = term.colorize("Environment & Framework", "bold") + (
        term.color256(env_count_str, 196, bold=True) if env_findings else ""
    )
    lines.append(hdr_env)
    if env.is_source_repo:
        lines.append(f"  Repository:  Framework source checkout ({repo_root})")
        lines.append(
            f"  Package:     agent-workflows {env.packaged_version or '0.1.0'} (source root)"
        )
    else:
        lines.append(f"  Repository:  Target project repository ({repo_root})")
        ver_info = f"{env.installed_version or 'not installed'}"
        if env.packaged_version:
            ver_info += f" (packaged: {env.packaged_version})"
        lines.append(f"  Version:     {ver_info} [{env.version_status}]")

    # awpypi: only shown when the opt-in probe actually ran, and it distinguishes a failed
    # lookup ("unknown") from a successful one, so an offline box is never read as up to date.
    if env.pypi_checked:
        if env.pypi_latest:
            lines.append(f"  PyPI latest: {env.pypi_latest}")
        else:
            lines.append("  PyPI latest: unknown (lookup failed or unpublished)")

    layout_info = env.layout
    if env.preset or env.backend:
        layout_info += f" (preset: {env.preset or 'standard'}, backend: {env.backend or 'repo-tracked'})"
    if "split-brain" in env.layout:
        lines.append(f"  Layout:      {term.color256(layout_info, 196, bold=True)}")
        lines.append(
            "  Warning:     Dual layouts detected (.aw/ and .agents/). Run 'aw migrate-layout' to consolidate."
        )
    else:
        lines.append(f"  Layout:      {layout_info}")
    if env.artifact_id_issuance_source != "unapplicable":
        if env.artifact_id_issuance_source == "explicit":
            if env.artifact_id_issuance_mode == "id6":
                aid_label = "id6 (explicit/paused)"
            else:
                aid_label = f"{env.artifact_id_issuance_mode} (explicit)"
        elif env.artifact_id_issuance_source == "absent":
            aid_label = f"{env.artifact_id_issuance_mode or 'id6'} (default)"
        elif env.artifact_id_issuance_source == "malformed":
            aid_label = f"{env.artifact_id_issuance_mode or 'id6'} (malformed fallback)"
        else:
            aid_label = str(env.artifact_id_issuance_mode or "id6")
        lines.append(f"  Artifact IDs: {aid_label}")
        if env.artifact_id_advisory:
            lines.append(f"  Advisory:    {env.artifact_id_advisory}")
    if env.completion_checks:
        _state_labels = {
            completion.REACHABLE_YES: "active",
            completion.REACHABLE_NO: "inactive",
            completion.REACHABLE_UNKNOWN: "unknown",
        }
        comp_summary = ", ".join(
            f"{entry['shell']}: {_state_labels.get(entry.get('reachable', ''), 'unknown')}"
            for entry in env.completion_checks
        )
        lines.append(f"  Completion:  {comp_summary}")
    if env.setup_needed:
        lines.append(
            f"  Notice:      {term.color256('Initial setup needed (setup-repo action open)', 214)}"
        )
    lines.append("")

    # 2. Git Working Tree
    git = report.git
    git_count_info = f" ({len(git.drift)} finding(s))" if git.drift else ""
    hdr_git = term.colorize("Git Working Tree", "bold") + (
        term.color256(git_count_info, 196 if git.conflicts else 214, bold=True)
        if git.drift
        else ""
    )
    lines.append(hdr_git)
    if not git.available:
        lines.append("  Git:         Not a git repository or git unavailable")
    else:
        track_parts = []
        if git.upstream:
            track_parts.append(f"tracking {git.upstream}")
            if git.ahead:
                track_parts.append(f"ahead {git.ahead}")
            if git.behind:
                track_parts.append(f"behind {git.behind}")
            if not git.ahead and not git.behind:
                track_parts.append("up to date")
        track_str = f" ({', '.join(track_parts)})" if track_parts else ""
        lines.append(f"  Branch:      {git.branch or 'HEAD'}{track_str}")

        if git.conflicts:
            lines.append(
                "  Conflicts:   "
                + term.color256(
                    f"{len(git.conflicts)} unmerged conflict(s)", 196, bold=True
                )
            )
            for c in git.conflicts:
                lines.append(f"    {term.color256('!', 196, bold=True)} {c}")

        if git.staged:
            lines.append(f"  Staged ({len(git.staged)}):")
            for code, p in git.staged:
                lines.append(f"    {term.color256('+', 46, bold=True)} [{code}] {p}")

        if git.modified:
            lines.append(f"  Unstaged modifications ({len(git.modified)}):")
            for code, p in git.modified:
                lines.append(f"    {term.color256('M', 214, bold=True)} [{code}] {p}")

        if git.untracked:
            lines.append(f"  Untracked files ({len(git.untracked)}):")
            for p in git.untracked:
                lines.append(f"    {term.color256('?', 39, bold=True)} {p}")

        if (
            not git.staged
            and not git.modified
            and not git.untracked
            and not git.conflicts
        ):
            lines.append("  Working tree: Clean (0 uncommitted or untracked changes)")
    lines.append("")

    # 3. Cross-Tree Attention & Release Gates
    attn = report.attention
    attn_count_info = f" ({len(attn.drift)} violation(s))" if attn.drift else ""
    hdr_attn = term.colorize("Cross-Tree Attention & Release Gates", "bold") + (
        term.color256(attn_count_info, 196, bold=True) if attn.drift else ""
    )
    lines.append(hdr_attn)
    if attn.drift:
        lines.append(
            "  Attention:   "
            + term.color256(
                f"INVALID ({len(attn.drift)} contract violation(s))", 196, bold=True
            )
        )
        for d in attn.drift:
            lines.append(f"    - {d.location}: {d.rule} {d.detail}")
    else:
        breakdown = ", ".join(f"{count} {cls}" for cls, count in attn.by_class.items())
        lines.append(
            f"  Attention:   Valid (0 contract violations across {attn.total_items} items: {breakdown})"
        )

    if attn.active_release:
        rb_str = (
            f" ({len(attn.release_blockers)} active release blocker(s))"
            if attn.release_blockers
            else " (0 active blockers)"
        )
        lines.append(f"  Release:     {attn.active_release}{rb_str}")
        if attn.release_blockers:
            for rb in attn.release_blockers:
                lines.append(f"    > {term.color256(rb, 208, bold=True)}")

    try:
        from agent_workflows import checkup as _chk

        _rec = _chk.read_checkup_record(repo_root)
        _chk_line = _chk.format_checkup_line(_rec, repo_root=repo_root)
        _is_warn = _chk.is_checkup_warning(_rec, repo_root)
        if _is_warn:
            lines.append(f"  Checkup:     {term.color256(_chk_line, 214, bold=True)}")
        else:
            lines.append(f"  Checkup:     {_chk_line}")
    except Exception:
        pass
    lines.append("")

    # 4. Security & Local Leak Sanitizer
    san = report.sanitizer
    san_count_info = f" ({len(san.findings)} finding(s))" if san.findings else ""
    hdr_san = term.colorize("Security & Local Leak Sanitizer", "bold") + (
        term.color256(san_count_info, 196, bold=True) if san.findings else ""
    )
    lines.append(hdr_san)
    if san.muted:
        lines.append(
            "  Sanitizer:   Muted via .aw/config/local-leaks-allowlist.toml (private repo)"
        )
    elif san.findings:
        lines.append(
            "  Sanitizer:   "
            + term.color256(
                f"{len(san.findings)} leak finding(s) detected", 196, bold=True
            )
        )
        for f in san.findings:
            sev = _canonical_sanitizer_severity(getattr(f, "severity", "error"))
            lines.append(f"    - {f.location}: {f.rule} ({sev}: {f.snippet})")
    else:
        lines.append("  Sanitizer:   Clean (0 maintainer/local leak findings)")
    lines.append("")

    # 5. Artifact Integrity & Schema Contracts
    art = report.artifacts
    art_count_info = f" ({len(art.all_drift)} finding(s))" if art.all_drift else ""
    hdr_art = term.colorize("Artifact Integrity & Schema Contracts", "bold") + (
        term.color256(art_count_info, 196 if art.all_drift else 214, bold=True)
        if art.all_drift
        else ""
    )
    lines.append(hdr_art)
    type_summaries = []
    for t, count in art.type_counts.items():
        drift_count = len(art.type_drift.get(t, []))
        if drift_count:
            type_summaries.append(f"{t}: {count} ({drift_count} drift)")
        else:
            type_summaries.append(f"{t}: {count} conforming")
    lines.append(f"  Inventory:   {', '.join(type_summaries)}")

    if art.executed_warnings:
        lines.append(
            f"  Warnings:    {len(art.executed_warnings)} historical non-conformance(s) in executed/ (use --include-executed to check strictly)"
        )
    if art.untracked_skipped:
        lines.append(
            f"  Notice:      Excluded {art.untracked_skipped} artifact(s) in untracked/ directories (use --include-untracked to include)"
        )
    # IPD 64bof-puw74 E-04: the shared audit's advisories, reported as facts and labelled ADVISORY so a
    # reader knows they do not fail the gate. Silence when clean, like the other sections.
    if art.audit_advisories:
        lines.append(
            f"  Advisory:    {len(art.audit_advisories)} artifact(s) whose declared status disagrees with their directory"
        )
        for d in art.audit_advisories:
            lines.append(f"    - {d.location}: {d.detail}")

    if art.all_drift:
        lines.append("  Findings:")
        groups = {}
        for d in art.all_drift:
            title, dir_str, fname, extra, fix = _categorize_drift(d, repo_root)
            key = (title, fix)
            if key not in groups:
                groups[key] = {}
            if dir_str not in groups[key]:
                groups[key][dir_str] = []
            groups[key][dir_str].append((fname, extra))

        for (title, fix), dir_map in groups.items():
            lines.append(f"    {term.color256('Issue: ' + title, 214, bold=True)}")
            for dir_str, files in dir_map.items():
                lines.append(f"    - {term.color256(dir_str, 39)}")
                for idx, (fname, extra) in enumerate(files, 1):
                    item_line = f"      {idx}. {fname}"
                    if extra:
                        item_line += f"\n         {term.color256('-> ' + extra, 244)}"
                    lines.append(item_line)
            lines.append(f"    {term.color256('Fix: ' + fix, 44)}")
            lines.append("")
    else:
        lines.append("")

    # 6. Instruction Budget
    ib = report.instruction_budget
    ib_count_info = f" ({len(ib.drift)} finding(s))" if ib.drift else ""
    hdr_ib = term.colorize("Instruction Budget", "bold") + (
        term.color256(ib_count_info, 214, bold=True) if ib.drift else ""
    )
    lines.append(hdr_ib)
    lines.append(f"  Host:        {ib.host} (cwd: {ib.cwd})")
    if ib.host == "codex" and ib.codex_spec_version:
        lines.append(f"  Spec:        {ib.codex_spec_version}")
    if (
        ib.limit_state
        in (
            instruction_budget.LIMIT_STATE_VERIFIED,
            instruction_budget.LIMIT_STATE_ESTIMATED,
        )
        and ib.effective_limit_bytes is not None
    ):
        lines.append(
            f"  Allowance:   {ib.effective_limit_bytes} bytes ({ib.limit_state})"
        )
    elif ib.limit_state == instruction_budget.LIMIT_STATE_DISABLED:
        lines.append("  Allowance:   disabled (0 bytes)")
    else:
        lines.append("  Allowance:   unknown (no verified host cap)")
    if ib.limit_source_note:
        lines.append(f"  Limit note:  {ib.limit_source_note}")
    if ib.excess_bytes > 0:
        budget_tail = f", excess: {ib.excess_bytes} bytes"
    elif ib.remaining_bytes is not None:
        budget_tail = f", remaining: {ib.remaining_bytes} bytes"
    else:
        budget_tail = ""
    lines.append(
        f"  Measured:    {ib.total_bytes} bytes "
        f"(AW block: {ib.aw_block_bytes}, project-owned: {ib.project_owned_bytes}{budget_tail})"
    )
    if ib.eligible_files:
        files_summary = ", ".join(
            f"{entry['path']} ({entry['total_bytes']} bytes)"
            for entry in ib.eligible_files
        )
        lines.append(f"  Files ({len(ib.eligible_files)}):   {files_summary}")
    else:
        lines.append("  Files (0):   none")
    if ib.first_affected_file:
        lines.append(
            f"  Affected:    first affected {ib.first_affected_file} (cause: {ib.primary_cause})"
        )
    if ib.omitted_later_files:
        lines.append(f"  Omitted:     {', '.join(ib.omitted_later_files)}")
    if ib.unreadable_files:
        for entry in ib.unreadable_files:
            lines.append(f"  Unreadable:  {entry['path']} ({entry['error']})")
    if ib.drift:
        for d in ib.drift:
            lines.append(f"  Warning:     {term.color256(d.detail, 214, bold=True)}")
    lines.append("")

    # 7. Installed Documentation Parity (rendered only when drift exists)
    drifted_parity = [e for e in report.doc_parity if e.recommended_action != "none"]
    if drifted_parity:
        hdr_parity = term.colorize("Installed Documentation Parity", "bold") + (
            term.color256(f" ({len(drifted_parity)} drifted)", 214, bold=True)
        )
        lines.append(hdr_parity)
        stock_count = sum(
            1 for e in drifted_parity if e.classification == "known-stale"
        )
        custom_count = sum(
            1 for e in drifted_parity if e.classification == "user-owned"
        )
        summary_parts: List[str] = []
        if stock_count:
            summary_parts.append(
                f"{stock_count} stock-outdated (upgrade via 'aw install')"
            )
        if custom_count:
            summary_parts.append(
                f"{custom_count} customized drift (clean via '/aw-setup-repo docs' or 'aw docs cleanup')"
            )
        lines.append(f"  Summary:     {'; '.join(summary_parts)}")
        for entry in drifted_parity:
            if entry.classification == "known-stale":
                lines.append(f"    - {entry.path}: known-stale (run 'aw install')")
            else:
                sig_parts: List[str] = []
                if entry.dangling_references:
                    sig_parts.append(
                        f"{len(entry.dangling_references)} dangling ref(s)"
                    )
                if entry.legacy_agents_references:
                    sig_parts.append(
                        f"{len(entry.legacy_agents_references)} legacy .agents/ ref(s)"
                    )
                if entry.boilerplate_signals:
                    sig_parts.append(
                        f"{len(entry.boilerplate_signals)} boilerplate signal(s)"
                    )
                sig_str = ", ".join(sig_parts) if sig_parts else "drift"
                lines.append(
                    f"    - {entry.path}: user-owned ({sig_str}; run '/aw-setup-repo docs' or 'aw docs cleanup')"
                )
        lines.append("")

    # Summary Line & Table
    lines.append("-" * 78)
    g, m, v, other = classify_summary_buckets(report.all_drift)

    if total_findings == 0:
        lines.append("aw doctor: no findings (repository is healthy).")
    else:
        buckets_str = format_summary_buckets(g, m, v, other)
        summary = f"aw doctor: {total_findings} finding(s) {buckets_str}."
        if (
            all(d.rule == "doctor.git-untracked" for d in report.all_drift)
            and report.all_drift
        ):
            summary += " - untracked files are informational, not errors"
        lines.append(summary)
        lines.append("")
        lines.append(term.colorize("Summary of issues and proposed fixes:", "bold"))

        summary_groups = {}
        for d in report.all_drift:
            rem = build_remediation(d, repo_root)
            key = (rem.title, rem.summary_fix)
            summary_groups[key] = summary_groups.get(key, 0) + 1

        for idx, ((title, fix), count) in enumerate(summary_groups.items(), 1):
            plural = "file" if count == 1 else "files"
            lines.append(f"  {idx}. {term.colorize(title, 'bold')} ({count} {plural})")
            lines.append(f"     {term.color256('Fix: ' + fix, 44)}")

    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------------------
# CLI Entrypoint
# --------------------------------------------------------------------------------------

_RUN_DOCTOR_CODE = getattr(run_doctor, "__code__", None)


def inspect_repo(
    repo_root: Path,
    include_untracked: bool = False,
    include_executed: bool = False,
    term: Optional[T.Term] = None,
    verbose_progress: bool = False,
    check_pypi: bool = False,
    cwd: Optional[Path] = None,
) -> CommandResult:
    """Run all doctor probes and assemble a typed CommandResult with fact parity across renderers."""
    report = collect_doctor_report(
        repo_root,
        include_untracked=include_untracked,
        include_executed=include_executed,
        term=term,
        verbose_progress=verbose_progress,
        check_pypi=check_pypi,
        cwd=cwd,
    )

    # Honor monkeypatched run_doctor in unit test suites
    if getattr(run_doctor, "__code__", None) is not _RUN_DOCTOR_CODE:
        try:
            report.all_drift = run_doctor(
                repo_root,
                include_untracked=include_untracked,
                include_executed=include_executed,
            )
        except TypeError:
            report.all_drift = run_doctor(repo_root)

    exit_code = core.drift_exit_code(report.all_drift)
    status = "clean" if exit_code == 0 else "findings"
    total_findings = len(report.all_drift)

    g, m, v, other = classify_summary_buckets(report.all_drift)

    if total_findings == 0:
        summary = "no findings (repository is healthy)."
    else:
        buckets_str = format_summary_buckets(g, m, v, other)
        summary = f"{total_findings} finding(s) {buckets_str}."

    diagnostics: List[Diagnostic] = []
    for d in report.all_drift:
        _title, _dir_str, _fname, _extra, fix = _categorize_drift(d, repo_root)
        diagnostics.append(
            Diagnostic(
                location=d.location,
                rule=d.rule,
                detail=d.detail,
                severity=getattr(d, "severity", "")
                or check_engine.rule_spec(d.rule).severity
                or "error",
                fix=fix or None,
            )
        )

    evidence: List[Evidence] = [
        Evidence(
            key="git",
            value={
                "available": report.git.available,
                "branch": report.git.branch,
                "staged": len(report.git.staged),
                "modified": len(report.git.modified),
                "untracked": len(report.git.untracked),
            },
            status="clean" if not report.git.drift else "findings",
        ),
        Evidence(
            key="env",
            value={
                "is_source_repo": report.env.is_source_repo,
                "layout": report.env.layout,
                "version_status": report.env.version_status,
                # awpypi: fact parity with the human renderer's "PyPI latest" line. Always
                # present so a machine consumer can tell "not checked" (False/None) from
                # "checked, lookup failed" (True/None) from a real answer (True/"1.2.0").
                "pypi_checked": report.env.pypi_checked,
                "pypi_latest": report.env.pypi_latest,
                "artifact_id_issuance_mode": report.env.artifact_id_issuance_mode,
                "artifact_id_issuance_source": report.env.artifact_id_issuance_source,
                "artifact_id_advisory": report.env.artifact_id_advisory,
                "completion_checks": list(report.env.completion_checks),
            },
            status="clean" if not report.env.drift else "findings",
        ),
        Evidence(
            key="attention",
            value={
                "total_items": report.attention.total_items,
                "by_class": dict(report.attention.by_class),
            },
            status="clean" if not report.attention.drift else "findings",
        ),
        Evidence(
            key="sanitizer",
            value=(
                {
                    "scanned_files": report.sanitizer.scanned_files,
                    "findings": len(report.sanitizer.findings),
                    "muted": True,
                }
                if report.sanitizer.muted
                else {
                    "scanned_files": report.sanitizer.scanned_files,
                    "findings": len(report.sanitizer.findings),
                }
            ),
            status="clean" if not report.sanitizer.findings else "findings",
        ),
        Evidence(
            key="artifacts",
            value={
                "type_counts": dict(report.artifacts.type_counts),
                "untracked_skipped": report.artifacts.untracked_skipped,
                "executed_warnings": len(report.artifacts.executed_warnings),
            },
            status="clean" if not report.artifacts.all_drift else "findings",
        ),
        Evidence(
            key="instruction_budget",
            value={
                "host": report.instruction_budget.host,
                "cwd": report.instruction_budget.cwd,
                "codex_spec_version": report.instruction_budget.codex_spec_version,
                "eligible_files": list(report.instruction_budget.eligible_files),
                "unreadable_files": list(report.instruction_budget.unreadable_files),
                "total_bytes": report.instruction_budget.total_bytes,
                "aw_block_bytes": report.instruction_budget.aw_block_bytes,
                "project_owned_bytes": report.instruction_budget.project_owned_bytes,
                "effective_limit_bytes": report.instruction_budget.effective_limit_bytes,
                "limit_state": report.instruction_budget.limit_state,
                "limit_source_note": report.instruction_budget.limit_source_note,
                "excess_bytes": report.instruction_budget.excess_bytes,
                "remaining_bytes": report.instruction_budget.remaining_bytes,
                "first_affected_file": report.instruction_budget.first_affected_file,
                "omitted_later_files": list(
                    report.instruction_budget.omitted_later_files
                ),
                "primary_cause": report.instruction_budget.primary_cause,
            },
            status="clean" if not report.instruction_budget.drift else "findings",
        ),
        Evidence(
            key="doc_parity",
            value={
                "total": len(report.doc_parity),
                "counts": {
                    "current": sum(
                        1 for e in report.doc_parity if e.classification == "current"
                    ),
                    "known-stale": sum(
                        1
                        for e in report.doc_parity
                        if e.classification == "known-stale"
                    ),
                    "user-owned": sum(
                        1 for e in report.doc_parity if e.classification == "user-owned"
                    ),
                },
                "drifted_files": [
                    e.to_dict()
                    for e in report.doc_parity
                    if e.recommended_action != "none"
                ],
            },
            status=(
                "clean"
                if not any(e.recommended_action != "none" for e in report.doc_parity)
                else "findings"
            ),
        ),
    ]

    try:
        from agent_workflows import checkup as _chk

        _rec = _chk.read_checkup_record(repo_root)
        _chk_line = _chk.format_checkup_line(_rec, repo_root=repo_root)
        _is_warn = _chk.is_checkup_warning(_rec, repo_root)
        evidence.append(
            Evidence(
                key="checkup",
                value={
                    "summary": _chk_line,
                    "warning": _is_warn,
                    "record": _rec,
                },
                status="clean" if not _is_warn else "findings",
            )
        )
    except Exception:
        pass

    _primary_next, next_actions = resolve_next_actions(report.all_drift, repo_root)

    return CommandResult(
        command="doctor",
        status=status,
        exit_code=exit_code,
        summary=summary,
        diagnostics=diagnostics,
        evidence=evidence,
        next_actions=next_actions,
        data={
            "report": report.to_dict(),
            "human_rendered": render_human_report(report, term or T.Term()),
            "counts": {"git": g, "names": m, "version": v},
        },
        complete=True,
    )


def run(
    args: Any,
    term: Optional[T.Term] = None,
    context: Optional[OutputContext] = None,
) -> int:
    """`aw doctor` entrypoint: run every probe, emit structured output via the renderer boundary,
    and return the standard 0/1 exit code."""
    explicit_dir = getattr(args, "dir", None)
    caller_cwd = Path.cwd().resolve()
    if explicit_dir:
        repo_root = project_context.resolve_verb_repo_root(explicit_dir)
    else:
        climbed = project_context.resolve_verb_repo_root(None)
        git_root = project_context._find_git_root(str(caller_cwd))
        if git_root is not None and climbed in Path(git_root).resolve().parents:
            repo_root = caller_cwd
        else:
            repo_root = climbed
    resolved_root = repo_root.resolve()
    if explicit_dir:
        probe_cwd = resolved_root
    else:
        try:
            caller_cwd.relative_to(resolved_root)
            probe_cwd = caller_cwd
        except ValueError:
            probe_cwd = resolved_root
    if context is None:
        if term is not None and not (
            getattr(args, "agent", False) or getattr(args, "as_agent", False)
        ):
            context = OutputContext(
                mode=OutputMode.HUMAN,
                color=term.color,
                stdout=term.stream or sys.stdout,
            )
        else:
            context = select_output(args)
    if term is None:
        term = T.Term(stream=context.stdout, color=context.color)

    include_all = getattr(args, "include_all", False)
    include_untracked = include_all or getattr(args, "include_untracked", False)
    include_executed = include_all or getattr(args, "include_executed", False)
    # awpypi: NOT folded into -a/--all; --all widens WHICH ARTIFACTS are checked, whereas this
    # adds a network call. Keeping it separate means `aw doctor -a` stays offline.
    check_pypi = getattr(args, "check_pypi", False)

    if context.is_human:
        # Human CLI mode: immediate start announcement and single probe execution
        term.line(
            f"{term.severity_label('info')} Starting aw doctor repository health check..."
        )
        term.stream.flush()

    result = inspect_repo(
        repo_root,
        include_untracked=include_untracked,
        include_executed=include_executed,
        term=term,
        verbose_progress=context.is_human,
        check_pypi=check_pypi,
        cwd=probe_cwd,
    )

    renderer = get_renderer(context)
    return renderer.emit(result, context)
