"""Read-only cross-repository federation peer resolver and git-ref artifact reader (Set awfed, Order 01).

This module implements the core federation primitives for backlog item ``41gun-meg27``
(IPD ``43rup-tad23``):

- ``QualifiedId(project, id6)`` collision-safe artifact identity key (D2);
- 3-tier read-only peer resolution (``local-binding`` > ``registry`` > ``sibling-dir``)
  with ``checkout_main_root`` support for linked runner worktrees, D4 tracked
  ``federation.name`` verification, D5 candidate filtering/worktree collapse/ambiguity
  reporting, D8(a) ``resolve_project_context`` delegation, D8(b) ``repository``-only
  backend enforcement, and two-layer path/symlink containment security;
- 4-step read-only git integration-ref resolution (``OQ-01`` refined remote-first with
  zero-remote local fallback and read-only ``local_ahead_hint``) and binary-framed
  ``git ls-tree -z`` + ``git cat-file --batch`` artifact inventory (D6, R4.4, R4.6).

Invariants:
- STRICTLY READ-ONLY ON PEERS (R4.6): never runs ``fetch``, ``checkout``, ``add``,
  ``commit``, ``merge``, or any file write in a peer repository, and always sets
  ``GIT_OPTIONAL_LOCKS=0`` with ``-c core.fsmonitor=false``.
- STDLIB-ONLY (Python 3.9+) beyond internal ``agent_workflows`` modules.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import subprocess
from typing import Any, Dict, List, NamedTuple, Optional, Sequence, Tuple, Union

from agent_workflows import artifact_core
from agent_workflows import artifact_meta
from agent_workflows import artifact_naming
from agent_workflows import layout
from agent_workflows import project_context
from agent_workflows import project_registry
from agent_workflows import project_schema
from agent_workflows import selectors

PEER_STATUS_RESOLVED = "resolved"
PEER_STATUS_UNAVAILABLE = "unavailable"
PEER_STATUS_AMBIGUOUS = "ambiguous-peer"

ROOT_SOURCE_LOCAL_BINDING = "local-binding"
ROOT_SOURCE_REGISTRY = "registry"
ROOT_SOURCE_SIBLING_DIR = "sibling-dir"

# Map top-level record tree directory names to (canonical_plural_type, artifact_meta_type).
_RECORD_TREE_TYPES: Dict[str, Tuple[str, str]] = {
    "plans": ("plans", "ipd"),
    "specs": ("specs", "spec"),
    "backlog": ("backlog", "backlog"),
    "prompts": ("prompts", "prompt"),
    "research": ("research", "research"),
    "releases": ("releases", "release"),
    "walkthroughs": ("walkthroughs", "walkthrough"),
    "roadmaps": ("roadmaps", "roadmap"),
}

_NON_ARTIFACT_BASENAMES = frozenset(("README.MD", "INDEX.MD", "TEMPLATE.MD"))
_SKIPPED_SUBDIRS = frozenset(
    set(layout.RECORD_SCAN_EXCLUDED_DIRS)
    | set(selectors.EXCLUDED_RECORD_DIRS)
    | {"untracked", "quarantine", "meta", "reviews", "comms"}
)

_LEGACY_BULLET_RE = re.compile(r"^\s*-\s+([A-Za-z][A-Za-z0-9_-]*):\s*(.*)$")
_PROMPT_META_ID_RE = re.compile(
    r"<!--\s*aw-prompt:[^>]*\bid=([0-9a-z-]+)\b[^>]*-->", re.ASCII
)
_H1_HEADING_RE = re.compile(r"^#\s+(.+)$")


class QualifiedId(NamedTuple):
    """Collision-safe ``(project, id6)`` key for multi-project views and graphs (D2)."""

    project: Optional[str]
    id6: str

    def format(self) -> str:
        if self.project:
            return f"{self.project}/{self.id6}"
        return self.id6

    def sort_key(self) -> Tuple[str, str]:
        return (self.project or "", self.id6)


@dataclass(frozen=True)
class PeerRefResolution:
    """Outcome of resolving a peer repository's integration git ref (D6, OQ-01)."""

    ok: bool
    ref_name: Optional[str] = None
    commit_hash: Optional[str] = None
    local_ahead_hint: Optional[str] = None
    reason: Optional[str] = None


@dataclass(frozen=True)
class PeerResolution:
    """Outcome of resolving one declared federation peer (R3.2, R3.3, D4, D5, D6, D8)."""

    name: str
    status: str
    root_source: Optional[str] = None
    peer_root: Optional[Path] = None
    records_rel: Optional[str] = None
    ref_name: Optional[str] = None
    commit_hash: Optional[str] = None
    local_ahead_hint: Optional[str] = None
    reason: Optional[str] = None
    candidates: Tuple[str, ...] = ()

    def to_dict(self, *, public: bool = False) -> Dict[str, Any]:
        data: Dict[str, Any] = {
            "name": self.name,
            "status": self.status,
            "root_source": self.root_source,
            "records_rel": self.records_rel,
            "ref_name": self.ref_name,
            "commit_hash": self.commit_hash,
            "local_ahead_hint": self.local_ahead_hint,
            "reason": self.reason,
        }
        if not public:
            data["peer_root"] = (
                str(self.peer_root) if self.peer_root is not None else None
            )
            data["candidates"] = list(self.candidates)
        return data


@dataclass(frozen=True)
class PeerArtifact:
    """Normalized read-only record read from a peer repository's integration ref (D6)."""

    id6: str
    artifact_type: str
    rel_path: str
    bucket: Optional[str] = None
    status: Optional[str] = None
    set_id: Optional[str] = None
    order: Optional[int] = None
    plan_role: Optional[str] = None
    title: Optional[str] = None
    priority: Optional[str] = None
    item_dependencies: Tuple[str, ...] = ()


@dataclass(frozen=True)
class PeerInventory:
    """Complete read-only artifact inventory of a peer repository at one git commit (D6)."""

    peer_root: Path
    ref_name: str
    commit_hash: str
    records_rel: str
    artifacts: Tuple[PeerArtifact, ...]
    by_id: Dict[str, Tuple[PeerArtifact, ...]]

    def get(self, id6: str) -> Tuple[PeerArtifact, ...]:
        return self.by_id.get(id6, ())

    def plans(self) -> Tuple[PeerArtifact, ...]:
        return tuple(a for a in self.artifacts if a.artifact_type == "plans")


# --------------------------------------------------------------------------------------
# Strictly read-only git helpers
# --------------------------------------------------------------------------------------


def _read_only_git_env() -> Dict[str, str]:
    env = dict(os.environ)
    env["GIT_OPTIONAL_LOCKS"] = "0"
    return env


def _run_git_text(
    repo_root: Path, args: Sequence[str], *, timeout: int = 15
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-c", "core.fsmonitor=false", "-C", str(repo_root), *args],
        capture_output=True,
        text=True,
        env=_read_only_git_env(),
        timeout=timeout,
        check=False,
    )


def _run_git_bytes(
    repo_root: Path,
    args: Sequence[str],
    *,
    input_bytes: Optional[bytes] = None,
    timeout: int = 30,
) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        ["git", "-c", "core.fsmonitor=false", "-C", str(repo_root), *args],
        input=input_bytes,
        capture_output=True,
        env=_read_only_git_env(),
        timeout=timeout,
        check=False,
    )


def _rev_parse_commit(peer_root: Path, ref_expr: str) -> Optional[str]:
    res = _run_git_text(
        peer_root,
        ["rev-parse", "--verify", "--end-of-options", f"{ref_expr}^{{commit}}"],
    )
    if res.returncode != 0:
        return None
    commit = res.stdout.strip()
    return commit if commit else None


def _symbolic_full_name(peer_root: Path, ref_expr: str) -> Optional[str]:
    res = _run_git_text(
        peer_root,
        ["rev-parse", "--verify", "--symbolic-full-name", "--end-of-options", ref_expr],
    )
    if res.returncode != 0:
        return None
    name = res.stdout.strip()
    return name if name else None


def _symbolic_ref_target(peer_root: Path, symref: str) -> Optional[str]:
    res = _run_git_text(peer_root, ["symbolic-ref", "--quiet", symref])
    if res.returncode != 0:
        return None
    target = res.stdout.strip()
    return target if target else None


def _compute_local_ahead_hint(
    peer_root: Path, ref_name: str, commit_hash: str
) -> Optional[str]:
    if not ref_name.startswith("refs/remotes/"):
        return None

    candidate_locals: List[str] = []
    if ref_name.endswith("/master"):
        candidate_locals = ["refs/heads/master", "refs/heads/main"]
    else:
        candidate_locals = ["refs/heads/main", "refs/heads/master"]

    local_branch: Optional[str] = None
    for cand in candidate_locals:
        if _rev_parse_commit(peer_root, cand) is not None:
            local_branch = cand
            break
    if local_branch is None:
        return None

    res = _run_git_text(
        peer_root, ["rev-list", "--count", f"{commit_hash}..{local_branch}"]
    )
    if res.returncode != 0:
        return None
    try:
        ahead = int(res.stdout.strip())
    except ValueError:
        return None
    if ahead < 1:
        return None
    short_branch = (
        local_branch[len("refs/heads/") :]
        if local_branch.startswith("refs/heads/")
        else local_branch
    )
    noun = "commit" if ahead == 1 else "commits"
    return f"local {short_branch} is {ahead} {noun} ahead of {ref_name}"


def resolve_peer_integration_ref(
    peer_root: Union[str, Path],
    configured_ref: Optional[str] = None,
) -> PeerRefResolution:
    """Resolve a peer repository's integration ref in four deterministic steps (OQ-01, D6).

    1. Explicit tracked ``federation.ref`` always wins (validated via
       ``project_schema.validate_federation_ref``; fails clearly if missing).
    2. If remote ``origin`` exists, resolve ``refs/remotes/origin/HEAD^{commit}``,
       falling back to ``refs/remotes/origin/main^{commit}`` then
       ``refs/remotes/origin/master^{commit}`` only when ``origin/HEAD`` is unset;
       fail clearly (``peer-ref-not-found``, naming ``git -C <peer> fetch origin``)
       if unfetched (never silently fall back to local ``refs/heads/main``).
    3. If no ``origin`` exists but other remotes exist, resolve
       ``refs/remotes/<sole-remote>/HEAD^{commit}`` when a single remote exists and
       has ``HEAD``; otherwise fail clearly asking for tracked ``federation.ref``.
    4. Only when zero remotes exist (local-only repo), fall back to
       ``refs/heads/main^{commit}`` then ``refs/heads/master^{commit}``.

    Strictly read-only: never invokes ``git fetch`` or mutates the peer repository.
    """
    peer_path = Path(peer_root).resolve()

    # Step 1: explicit tracked federation.ref always wins.
    if configured_ref is not None:
        if not project_schema.validate_federation_ref(configured_ref):
            raise ValueError(
                f"Invalid federation.ref {configured_ref!r}: unsafe or malformed git ref"
            )
        commit_hash = _rev_parse_commit(peer_path, configured_ref)
        if commit_hash is None:
            return PeerRefResolution(
                ok=False,
                reason=(
                    f"peer-ref-not-found: configured federation.ref {configured_ref!r} "
                    "not found in peer repository"
                ),
            )
        sym_name = _symbolic_full_name(peer_path, configured_ref) or configured_ref
        if sym_name.endswith("/HEAD"):
            target = _symbolic_ref_target(peer_path, sym_name)
            if target:
                sym_name = target
        hint = _compute_local_ahead_hint(peer_path, sym_name, commit_hash)
        return PeerRefResolution(
            ok=True,
            ref_name=sym_name,
            commit_hash=commit_hash,
            local_ahead_hint=hint,
        )

    # Inspect configured remotes (strictly read-only).
    rem_res = _run_git_text(peer_path, ["remote"])
    if rem_res.returncode != 0:
        return PeerRefResolution(
            ok=False,
            reason="peer-ref-not-found: peer directory is not a readable git repository",
        )
    remotes = [ln.strip() for ln in rem_res.stdout.splitlines() if ln.strip()]

    # Step 2: remote 'origin' exists -> remote-first, no silent fallback to local main.
    if "origin" in remotes:
        origin_head_target = _symbolic_ref_target(peer_path, "refs/remotes/origin/HEAD")
        origin_head_commit = _rev_parse_commit(peer_path, "refs/remotes/origin/HEAD")
        if origin_head_commit is not None:
            resolved_ref = origin_head_target or "refs/remotes/origin/HEAD"
            hint = _compute_local_ahead_hint(
                peer_path, resolved_ref, origin_head_commit
            )
            return PeerRefResolution(
                ok=True,
                ref_name=resolved_ref,
                commit_hash=origin_head_commit,
                local_ahead_hint=hint,
            )

        # Only fall back to origin/main then origin/master when origin/HEAD is unset.
        if origin_head_target is None:
            for cand_ref in ("refs/remotes/origin/main", "refs/remotes/origin/master"):
                commit_hash = _rev_parse_commit(peer_path, cand_ref)
                if commit_hash is not None:
                    hint = _compute_local_ahead_hint(peer_path, cand_ref, commit_hash)
                    return PeerRefResolution(
                        ok=True,
                        ref_name=cand_ref,
                        commit_hash=commit_hash,
                        local_ahead_hint=hint,
                    )

        return PeerRefResolution(
            ok=False,
            reason=(
                "peer-ref-not-found: remote 'origin' exists but has no fetched "
                "integration ref; run `git -C <peer> fetch origin`"
            ),
        )

    # Step 3: no 'origin', but one or more other remotes exist.
    if remotes:
        if len(remotes) == 1:
            sole = remotes[0]
            sole_head = f"refs/remotes/{sole}/HEAD"
            if project_schema.validate_federation_ref(sole_head):
                commit_hash = _rev_parse_commit(peer_path, sole_head)
                if commit_hash is not None:
                    resolved_ref = (
                        _symbolic_ref_target(peer_path, sole_head) or sole_head
                    )
                    hint = _compute_local_ahead_hint(
                        peer_path, resolved_ref, commit_hash
                    )
                    return PeerRefResolution(
                        ok=True,
                        ref_name=resolved_ref,
                        commit_hash=commit_hash,
                        local_ahead_hint=hint,
                    )
            return PeerRefResolution(
                ok=False,
                reason=(
                    f"peer-ref-not-found: remote {sole!r} has no fetched HEAD ref; "
                    "set tracked federation.ref in the peer project.json"
                ),
            )
        joined = ", ".join(sorted(remotes))
        return PeerRefResolution(
            ok=False,
            reason=(
                f"peer-ref-not-found: multiple non-origin remotes ({joined}) exist; "
                "set tracked federation.ref in the peer project.json"
            ),
        )

    # Step 4: zero remotes (local-only repository) -> local main then master.
    for local_ref in ("refs/heads/main", "refs/heads/master"):
        commit_hash = _rev_parse_commit(peer_path, local_ref)
        if commit_hash is not None:
            return PeerRefResolution(
                ok=True,
                ref_name=local_ref,
                commit_hash=commit_hash,
                local_ahead_hint=None,
            )

    return PeerRefResolution(
        ok=False,
        reason=(
            "peer-ref-not-found: local repository has neither refs/heads/main nor "
            "refs/heads/master; set tracked federation.ref in the peer project.json"
        ),
    )


# --------------------------------------------------------------------------------------
# Policy reading and peer resolution (E-03)
# --------------------------------------------------------------------------------------


def _read_json_dict(path: Path) -> Optional[Dict[str, Any]]:
    try:
        if not path.is_file():
            return None
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, json.JSONDecodeError):
        return None


def _read_local_pin_entry(
    current_repo: Path, main_repo: Path, peer_name: str, eff_aw_home: str
) -> Tuple[bool, Optional[Any], Optional[str]]:
    """Look up ``federation.paths.<peer_name>`` in local.json (worktree then main_repo).

    Returns ``(pin_present, raw_path_or_none, validation_error_or_none)``.
    Fails closed when a pin exists for ``peer_name`` even if its value is invalid.
    """
    candidates: List[Path] = []
    try:
        cfg_dir = project_context.project_config_dir(current_repo, aw_home=eff_aw_home)
        candidates.append(Path(cfg_dir) / "local.json")
    except Exception:
        candidates.append(current_repo / ".aw" / "config" / "local.json")

    main_local = main_repo / ".aw" / "config" / "local.json"
    if all(
        os.path.normcase(os.path.abspath(str(c)))
        != os.path.normcase(os.path.abspath(str(main_local)))
        for c in candidates
    ):
        candidates.append(main_local)

    for local_file in candidates:
        raw = _read_json_dict(local_file)
        if raw is None:
            continue
        raw_fed = raw.get("federation")
        if not isinstance(raw_fed, dict):
            continue
        raw_paths = raw_fed.get("paths")
        if not isinstance(raw_paths, dict):
            continue
        if peer_name not in raw_paths:
            continue
        raw_val = raw_paths[peer_name]
        # Validate through parse_local_binding to enforce exact local binding schema rules.
        try:
            parsed = project_schema.parse_local_binding(
                {"schema_version": 2, "federation": {"paths": {peer_name: raw_val}}}
            )
            pin_val = (parsed.federation or {}).get("paths", {}).get(peer_name)
            return True, pin_val, None
        except ValueError as exc:
            return True, raw_val, f"path-security-error: {exc}"

    return False, None, None


def _check_candidate_layer1_security(
    eff_aw_home: str, candidate_raw: str
) -> Tuple[Optional[Path], Optional[str]]:
    """Layer 1 path security: traversal, control chars, registry security, existence."""
    if not isinstance(candidate_raw, str) or not candidate_raw.strip():
        return None, "path-security-error: empty candidate path"
    if any(ord(ch) < 0x20 or ord(ch) == 0x7F for ch in candidate_raw):
        return None, "path-security-error: control characters in candidate path"
    norm = candidate_raw.replace("\\", "/")
    if ".." in norm.split("/"):
        return (
            None,
            f"path-security-error: path traversal '..' detected in {candidate_raw!r}",
        )
    try:
        project_registry._check_registry_path_security(eff_aw_home, norm)
    except project_registry.RegistrySecurityError as exc:
        return None, f"path-security-error: {exc}"

    expanded = Path(candidate_raw).expanduser()
    if not expanded.exists() or not expanded.is_dir():
        return None, f"peer-path-not-found: {candidate_raw}"
    try:
        return expanded.resolve(), None
    except OSError as exc:
        return None, f"path-security-error: {exc}"


def _verify_peer_candidate(
    candidate_raw: Union[str, Path],
    peer_name: str,
    root_source: str,
    eff_aw_home: str,
) -> PeerResolution:
    """Verify one peer checkout through security, context, backend, name, and ref gates."""
    raw_str = str(candidate_raw)
    peer_root_canon, sec_err = _check_candidate_layer1_security(eff_aw_home, raw_str)
    if sec_err is not None or peer_root_canon is None:
        return PeerResolution(
            name=peer_name,
            status=PEER_STATUS_UNAVAILABLE,
            root_source=root_source,
            reason=sec_err or "peer-path-not-found",
        )

    # Step 2 (D8(a)): delegate root/config discovery to resolve_project_context.
    try:
        ctx = project_context.resolve_project_context(
            target_repo=str(peer_root_canon),
            aw_home=eff_aw_home,
        )
    except project_context.PathSecurityError as exc:
        return PeerResolution(
            name=peer_name,
            status=PEER_STATUS_UNAVAILABLE,
            root_source=root_source,
            peer_root=peer_root_canon,
            reason=f"path-security-error: {exc}",
        )
    except (
        project_context.ProjectContextError,
        project_registry.RegistrySecurityError,
        ValueError,
        OSError,
    ) as exc:
        return PeerResolution(
            name=peer_name,
            status=PEER_STATUS_UNAVAILABLE,
            root_source=root_source,
            peer_root=peer_root_canon,
            reason=f"peer-context-error: {exc}",
        )

    # D8(b): first-version federation supports records_backend == "repository" only.
    backend_err = project_schema.check_federation_backend_supported(ctx.records_backend)
    if backend_err is not None:
        return PeerResolution(
            name=peer_name,
            status=PEER_STATUS_UNAVAILABLE,
            root_source=root_source,
            peer_root=peer_root_canon,
            reason=backend_err,
        )

    # Layer 2 security: canonical config_project and records must stay strictly inside peer_root.
    physical = ctx.physical_classes or {}
    config_proj_str = physical.get(project_schema.RootClass.CONFIG_PROJECT.value)
    records_str = physical.get(
        project_schema.RootClass.RECORDS.value
    ) or ctx.logical_roots.get("records")
    if not config_proj_str or not records_str:
        return PeerResolution(
            name=peer_name,
            status=PEER_STATUS_UNAVAILABLE,
            root_source=root_source,
            peer_root=peer_root_canon,
            reason="peer-context-error: missing config_project or records root",
        )

    try:
        config_proj_canon = Path(config_proj_str).resolve()
        records_canon = Path(records_str).resolve()
        config_proj_canon.relative_to(peer_root_canon)
        records_rel = records_canon.relative_to(peer_root_canon).as_posix()
    except (ValueError, OSError):
        return PeerResolution(
            name=peer_name,
            status=PEER_STATUS_UNAVAILABLE,
            root_source=root_source,
            peer_root=peer_root_canon,
            reason="path-security-error: symlink escape outside peer_root",
        )

    # D4: verify tracked federation.name matches requested peer_name exactly.
    raw_proj = _read_json_dict(config_proj_canon)
    if raw_proj is None:
        return PeerResolution(
            name=peer_name,
            status=PEER_STATUS_UNAVAILABLE,
            root_source=root_source,
            peer_root=peer_root_canon,
            records_rel=records_rel,
            reason="peer-config-not-found: peer project.json is missing or unreadable",
        )

    try:
        parsed_proj = project_schema.parse_portable_policy(raw_proj)
    except ValueError as exc:
        return PeerResolution(
            name=peer_name,
            status=PEER_STATUS_UNAVAILABLE,
            root_source=root_source,
            peer_root=peer_root_canon,
            records_rel=records_rel,
            reason=f"peer-invalid-config: {exc}",
        )

    fed_block = parsed_proj.federation
    actual_name = fed_block.get("name") if isinstance(fed_block, dict) else None
    if actual_name != peer_name:
        return PeerResolution(
            name=peer_name,
            status=PEER_STATUS_UNAVAILABLE,
            root_source=root_source,
            peer_root=peer_root_canon,
            records_rel=records_rel,
            reason=(
                f"peer-name-mismatch: expected federation.name {peer_name!r}, "
                f"got {actual_name!r}"
            ),
        )

    configured_ref = fed_block.get("ref") if isinstance(fed_block, dict) else None

    # D6 / OQ-01: resolve integration ref strictly read-only.
    try:
        ref_res = resolve_peer_integration_ref(
            peer_root_canon, configured_ref=configured_ref
        )
    except ValueError as exc:
        return PeerResolution(
            name=peer_name,
            status=PEER_STATUS_UNAVAILABLE,
            root_source=root_source,
            peer_root=peer_root_canon,
            records_rel=records_rel,
            reason=f"peer-invalid-config: {exc}",
        )

    if not ref_res.ok or not ref_res.ref_name or not ref_res.commit_hash:
        return PeerResolution(
            name=peer_name,
            status=PEER_STATUS_UNAVAILABLE,
            root_source=root_source,
            peer_root=peer_root_canon,
            records_rel=records_rel,
            reason=ref_res.reason or "peer-ref-not-found",
        )

    return PeerResolution(
        name=peer_name,
        status=PEER_STATUS_RESOLVED,
        root_source=root_source,
        peer_root=peer_root_canon,
        records_rel=records_rel,
        ref_name=ref_res.ref_name,
        commit_hash=ref_res.commit_hash,
        local_ahead_hint=ref_res.local_ahead_hint,
        reason=None,
        candidates=(),
    )


def _registry_candidate_name_matches(
    candidate_root: Path, peer_name: str, eff_aw_home: str
) -> Optional[bool]:
    """Return True if candidate declares ``federation.name == peer_name``, False on mismatch,
    or None if context/security inspection failed (caller should keep it for Step 2 reporting)."""
    try:
        ctx = project_context.resolve_project_context(
            target_repo=str(candidate_root),
            aw_home=eff_aw_home,
        )
    except (
        project_context.ProjectContextError,
        project_context.PathSecurityError,
        project_registry.RegistrySecurityError,
        ValueError,
        OSError,
    ):
        return None

    physical = ctx.physical_classes or {}
    config_proj_str = physical.get(project_schema.RootClass.CONFIG_PROJECT.value)
    if not config_proj_str:
        return False
    raw_proj = _read_json_dict(Path(config_proj_str))
    if raw_proj is None:
        return False
    raw_fed = raw_proj.get("federation")
    if not isinstance(raw_fed, dict):
        return False
    return raw_fed.get("name") == peer_name


def _collect_registry_candidates(
    peer_name: str, eff_aw_home: str
) -> Tuple[List[Path], Optional[str]]:
    """Filter and collapse AW_HOME registry candidates for ``peer_name`` (D5).

    Drops missing paths and D4 name mismatches; collapses linked worktrees sharing a git
    ``common_dir`` to their main worktree. Returns ``(distinct_roots, security_error)``.
    """
    reg_path = project_registry.get_registry_path(eff_aw_home)
    reg_data = project_registry.load_registry(reg_path)
    projects = reg_data.get("projects", {})
    if not isinstance(projects, dict):
        return [], None

    raw_paths: List[str] = []
    for pid, raw in projects.items():
        if not isinstance(raw, dict):
            continue
        entry = project_registry._entry_from_raw(pid, raw)
        if entry.federation_name == peer_name:
            raw_paths.extend(entry.target_paths)

    if not raw_paths:
        return [], None

    collapsed: Dict[str, Path] = {}
    first_sec_err: Optional[str] = None
    for raw_tp in raw_paths:
        norm = raw_tp.replace("\\", "/")
        if ".." in norm.split("/"):
            if first_sec_err is None:
                first_sec_err = (
                    f"path-security-error: path traversal '..' detected in {raw_tp!r}"
                )
            continue
        p = Path(raw_tp).expanduser()
        if not p.exists() or not p.is_dir():
            continue  # D5(a): drop missing paths
        try:
            p_canon = p.resolve()
        except OSError:
            continue

        # D5(b): collapse candidates sharing a git common_dir to their main worktree.
        common_dir = project_registry.get_git_common_dir(str(p_canon))
        if common_dir is not None:
            main_wt = project_context.checkout_main_root(p_canon)
            rep_root = main_wt.resolve() if main_wt is not None else p_canon
            key = f"git:{common_dir}"
        else:
            rep_root = p_canon
            key = f"path:{p_canon.as_posix()}"

        if key not in collapsed:
            collapsed[key] = rep_root

    # D5(a): drop candidates whose tracked federation.name mismatches.
    matching: List[Path] = []
    for rep_root in collapsed.values():
        match_state = _registry_candidate_name_matches(rep_root, peer_name, eff_aw_home)
        if match_state is False:
            continue
        matching.append(rep_root)

    matching.sort(key=lambda p: p.as_posix())
    return matching, first_sec_err


def resolve_peer(
    current_repo: Union[str, Path],
    peer_name: str,
    *,
    aw_home: Optional[str] = None,
) -> PeerResolution:
    """Resolve one declared federation peer read-only in exact R3.2 precedence order.

    1. Machine-local ``local.json`` ``federation.paths.<name>`` (failing closed on any
       broken pin rather than falling through);
    2. ``AW_HOME`` ``registry.json`` entries matching ``federation_name == <name>``
       (filtering missing/mismatched entries, collapsing worktrees sharing a git
       ``common_dir`` to their main worktree, and returning ``ambiguous-peer`` when
       multiple distinct repositories remain);
    3. Sibling directory ``<main_repo.parent>/<name>`` holding ``.aw/``.
    """
    if not project_schema.validate_federation_name(peer_name):
        return PeerResolution(
            name=str(peer_name),
            status=PEER_STATUS_UNAVAILABLE,
            reason=f"invalid-federation-name: {peer_name!r}",
        )

    current_path = Path(current_repo).resolve()
    main_repo = project_context.checkout_main_root(current_path) or current_path
    eff_aw_home, _, _ = project_context._resolve_effective_aw_home(aw_home=aw_home)

    # Tier 1: machine-local local.json federation.paths.<peer_name> (fail closed).
    pin_present, pin_val, pin_err = _read_local_pin_entry(
        current_path, main_repo, peer_name, eff_aw_home
    )
    if pin_present:
        if pin_err is not None or not isinstance(pin_val, str):
            return PeerResolution(
                name=peer_name,
                status=PEER_STATUS_UNAVAILABLE,
                root_source=ROOT_SOURCE_LOCAL_BINDING,
                reason=pin_err or "path-security-error: invalid local federation pin",
            )
        return _verify_peer_candidate(
            pin_val, peer_name, ROOT_SOURCE_LOCAL_BINDING, eff_aw_home
        )

    # Tier 2: AW_HOME registry.json entries matching federation_name.
    reg_candidates, reg_sec_err = _collect_registry_candidates(peer_name, eff_aw_home)
    if len(reg_candidates) > 1:
        cand_strs = tuple(p.as_posix() for p in reg_candidates)
        return PeerResolution(
            name=peer_name,
            status=PEER_STATUS_AMBIGUOUS,
            root_source=ROOT_SOURCE_REGISTRY,
            candidates=cand_strs,
            reason=(
                f"ambiguous-peer: multiple repositories match federation name "
                f"{peer_name!r} ({', '.join(cand_strs)}); pin one in "
                f".aw/config/local.json under federation.paths.{peer_name}"
            ),
        )
    if len(reg_candidates) == 1:
        return _verify_peer_candidate(
            reg_candidates[0], peer_name, ROOT_SOURCE_REGISTRY, eff_aw_home
        )
    if reg_sec_err is not None:
        return PeerResolution(
            name=peer_name,
            status=PEER_STATUS_UNAVAILABLE,
            root_source=ROOT_SOURCE_REGISTRY,
            reason=reg_sec_err,
        )

    # Tier 3: sibling directory <main_repo.parent>/<peer_name> holding .aw/.
    sibling = main_repo.parent / peer_name
    if sibling.is_dir() and (sibling / ".aw").exists():
        return _verify_peer_candidate(
            sibling, peer_name, ROOT_SOURCE_SIBLING_DIR, eff_aw_home
        )

    return PeerResolution(
        name=peer_name,
        status=PEER_STATUS_UNAVAILABLE,
        root_source=None,
        reason=(
            f"peer-not-found: no local binding, registry entry, or sibling "
            f"directory for peer {peer_name!r}"
        ),
    )


def read_project_federation_config(
    repo_root: Union[str, Path],
    *,
    aw_home: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """Read the parsed tracked ``federation`` block for ``repo_root`` via ``resolve_project_context``."""
    eff_aw_home, _, _ = project_context._resolve_effective_aw_home(aw_home=aw_home)
    ctx = project_context.resolve_project_context(
        target_repo=str(Path(repo_root).resolve()),
        aw_home=eff_aw_home,
    )
    physical = ctx.physical_classes or {}
    config_proj_str = physical.get(project_schema.RootClass.CONFIG_PROJECT.value)
    if not config_proj_str:
        return None
    raw_proj = _read_json_dict(Path(config_proj_str))
    if raw_proj is None:
        return None
    parsed = project_schema.parse_portable_policy(raw_proj)
    return parsed.federation


def resolve_all_peers(
    current_repo: Union[str, Path],
    *,
    aw_home: Optional[str] = None,
) -> List[PeerResolution]:
    """Resolve every peer declared in ``current_repo``'s tracked ``federation.peers`` list."""
    fed = read_project_federation_config(current_repo, aw_home=aw_home)
    if not isinstance(fed, dict):
        return []
    peers = fed.get("peers")
    if not isinstance(peers, list):
        return []
    return [
        resolve_peer(current_repo, peer_name, aw_home=aw_home) for peer_name in peers
    ]


# --------------------------------------------------------------------------------------
# Read-only git-plumbing artifact inventory (E-04)
# --------------------------------------------------------------------------------------


def _git_cat_file_batch(
    peer_root: Path, specs: Sequence[str]
) -> Dict[str, Optional[bytes]]:
    """Batch-read git blobs in binary mode, slicing exact declared byte lengths."""
    if not specs:
        return {}
    stdin_bytes = "".join(f"{spec}\n" for spec in specs).encode("utf-8")
    proc = _run_git_bytes(peer_root, ["cat-file", "--batch"], input_bytes=stdin_bytes)
    if proc.returncode != 0:
        return {spec: None for spec in specs}

    buf = proc.stdout
    buf_len = len(buf)
    pos = 0
    results: Dict[str, Optional[bytes]] = {}
    for spec in specs:
        if pos >= buf_len:
            results[spec] = None
            continue
        nl = buf.find(b"\n", pos)
        if nl == -1:
            results[spec] = None
            pos = buf_len
            continue
        header = buf[pos:nl].decode("utf-8", errors="replace")
        pos = nl + 1
        if header.endswith(" missing") or header.endswith(" ambiguous"):
            results[spec] = None
            continue
        parts = header.rsplit(" ", 2)
        if len(parts) != 3:
            results[spec] = None
            continue
        try:
            size = int(parts[2])
        except ValueError:
            results[spec] = None
            continue
        payload = buf[pos : pos + size]
        pos += size
        if pos < buf_len and buf[pos : pos + 1] == b"\n":
            pos += 1
        results[spec] = payload
    return results


def _classify_records_subpath(
    sub_rel: str,
) -> Optional[Tuple[str, str, Optional[str], str]]:
    """Classify a path relative to ``records_rel``.

    Returns ``(artifact_type, meta_type, bucket, basename)`` or ``None`` if the path
    should be skipped.
    """
    parts = [p for p in sub_rel.split("/") if p]
    if len(parts) < 2:
        return None

    # Support legacy records/docs/<tree>/... paths as well as standard records/<tree>/...
    if parts[0] == "docs" and len(parts) >= 3 and parts[1] in _RECORD_TREE_TYPES:
        tree_name = parts[1]
        rest = parts[2:]
    elif parts[0] in _RECORD_TREE_TYPES:
        tree_name = parts[0]
        rest = parts[1:]
    else:
        return None

    if not rest:
        return None
    basename = rest[-1]
    if not basename.endswith(".md") or basename.startswith("."):
        return None
    if basename.upper() in _NON_ARTIFACT_BASENAMES:
        return None
    if basename.endswith(".review.md"):
        return None

    subdirs = rest[:-1]
    if any(sd in _SKIPPED_SUBDIRS or sd.startswith(".") for sd in subdirs):
        return None

    artifact_type, meta_type = _RECORD_TREE_TYPES[tree_name]
    # First directory segment under the tree is the bucket (handles weekly/monthly shards
    # such as plans/executed/2026-W50/... -> bucket="executed").
    bucket = subdirs[0] if subdirs else None
    return artifact_type, meta_type, bucket, basename


def _extract_item_deps_from_meta(raw_val: Any) -> Tuple[str, ...]:
    if raw_val is None:
        return ()
    if isinstance(raw_val, list):
        out: List[str] = []
        for entry in raw_val:
            if isinstance(entry, dict):
                raw_edge = entry.get("raw")
                if isinstance(raw_edge, str) and raw_edge.strip():
                    out.append(raw_edge.strip())
            elif isinstance(entry, str) and entry.strip():
                out.append(entry.strip())
        return tuple(out)
    if isinstance(raw_val, str):
        return _split_item_deps_str(raw_val)
    return ()


def _split_item_deps_str(raw_str: str) -> Tuple[str, ...]:
    cleaned = raw_str.strip()
    if not cleaned or cleaned.lower() in ("none", "unresolved"):
        return ()
    tokens = [tok.strip().strip("`") for tok in cleaned.split(",")]
    return tuple(tok for tok in tokens if tok)


def _extract_md_title(md_text: str, artifact_type: str) -> Optional[str]:
    lines = md_text.splitlines()
    idx = 0
    if lines and lines[0].strip() == "---":
        idx = 1
        while idx < len(lines) and lines[idx].strip() != "---":
            idx += 1
        if idx < len(lines):
            idx += 1

    in_summary = False
    for line in lines[idx:]:
        stripped = line.strip()
        if not stripped or stripped.startswith("<!--"):
            continue
        m_h1 = _H1_HEADING_RE.match(stripped)
        if m_h1:
            return m_h1.group(1).strip()
        if artifact_type == "backlog":
            if stripped == "## Summary":
                in_summary = True
                continue
            if in_summary:
                if stripped.startswith("#"):
                    break
                return stripped
    return None


def _parse_legacy_header_fields(md_text: str) -> Dict[str, str]:
    """Extract legacy bullet metadata from the leading header region (before first ``## ``)."""
    lines = md_text.splitlines()
    idx = 0
    if lines and lines[0].strip() == "---":
        idx = 1
        while idx < len(lines) and lines[idx].strip() != "---":
            idx += 1
        if idx < len(lines):
            idx += 1

    fields: Dict[str, str] = {}
    in_fence = False
    for line in lines[idx:]:
        stripped = line.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if stripped.startswith("## "):
            break
        m = _LEGACY_BULLET_RE.match(line)
        if m:
            key = m.group(1).strip().lower()
            val = m.group(2).strip()
            if key not in fields:
                fields[key] = val
    return fields


def _extract_prompt_comment_id(md_text: str) -> Optional[str]:
    m = _PROMPT_META_ID_RE.search(md_text[:2048])
    if m and artifact_core.is_valid_artifact_id(m.group(1)):
        return m.group(1)
    return None


def inventory_peer_at_ref(
    peer_root: Union[str, Path],
    ref_name: str,
    records_rel: str = ".aw/records",
) -> PeerInventory:
    """Build a complete read-only ``PeerInventory`` exclusively from a peer's git ref commit (D6).

    Lists tracked paths via ``git -C <peer> ls-tree -r -z --name-only <commit> -- <records_rel>/``
    and batch-reads ``meta/<id>.jsonl`` logs (authoritative post-cutover metadata replayed via
    ``artifact_meta.replay``) plus markdown blobs (front-matter mirror / legacy header fallback)
    via ``git -C <peer> cat-file --batch`` in binary mode.
    """
    if not project_schema.validate_federation_ref(ref_name):
        raise ValueError(
            f"Invalid federation ref {ref_name!r}: unsafe or malformed git ref"
        )

    rec_norm = records_rel.replace("\\", "/").strip("/")
    if not rec_norm or rec_norm.startswith("-") or ".." in rec_norm.split("/"):
        raise ValueError(f"Invalid records_rel {records_rel!r}")

    peer_path = Path(peer_root).resolve()
    commit_hash = _rev_parse_commit(peer_path, ref_name)
    if commit_hash is None:
        raise ValueError(
            f"peer-ref-not-found: ref {ref_name!r} does not resolve to a commit"
        )

    ls_proc = _run_git_bytes(
        peer_path,
        ["ls-tree", "-r", "-z", "--name-only", commit_hash, "--", f"{rec_norm}/"],
    )
    if ls_proc.returncode != 0:
        raise ValueError(
            f"Failed to list tree at {ref_name!r} ({commit_hash}): "
            f"{ls_proc.stderr.decode('utf-8', errors='replace').strip()}"
        )

    raw_paths = [
        chunk.decode("utf-8", errors="replace")
        for chunk in ls_proc.stdout.split(b"\x00")
        if chunk
    ]

    prefix = f"{rec_norm}/"
    meta_paths: Dict[str, str] = {}
    md_entries: List[Tuple[str, str, str, Optional[str], str]] = []

    for rel_path in raw_paths:
        if not rel_path.startswith(prefix):
            continue
        sub_rel = rel_path[len(prefix) :]
        if sub_rel.startswith("meta/") and sub_rel.endswith(".jsonl"):
            meta_rest = sub_rel[len("meta/") :]
            if "/" not in meta_rest:
                stem = meta_rest[: -len(".jsonl")]
                if artifact_core.is_valid_artifact_id(stem):
                    meta_paths[stem] = rel_path
            continue

        classified = _classify_records_subpath(sub_rel)
        if classified is not None:
            artifact_type, meta_type, bucket, basename = classified
            md_entries.append((rel_path, artifact_type, meta_type, bucket, basename))

    # Batch-read all candidate markdown blobs AND all meta logs in one cat-file invocation.
    blob_specs: List[str] = []
    seen_specs: set[str] = set()
    for rel_path, _, _, _, _ in md_entries:
        spec = f"{commit_hash}:{rel_path}"
        if spec not in seen_specs:
            seen_specs.add(spec)
            blob_specs.append(spec)
    for meta_rel in meta_paths.values():
        spec = f"{commit_hash}:{meta_rel}"
        if spec not in seen_specs:
            seen_specs.add(spec)
            blob_specs.append(spec)

    blobs = _git_cat_file_batch(peer_path, blob_specs)

    artifacts: List[PeerArtifact] = []
    for rel_path, artifact_type, meta_type, bucket, basename in md_entries:
        md_bytes = blobs.get(f"{commit_hash}:{rel_path}")
        if md_bytes is None:
            continue
        md_text = md_bytes.decode("utf-8", errors="replace")

        # Extract filename-encoded metadata via artifact_naming.
        fname_match = artifact_naming.parse_clustered(
            basename
        ) or artifact_naming.parse_clustered_prefix(basename)
        fname_id6: Optional[str] = None
        fname_set_id: Optional[str] = None
        fname_order: Optional[int] = None
        if fname_match is not None:
            cand_id = fname_match.group("id6")
            if artifact_core.is_valid_artifact_id(cand_id):
                fname_id6 = cand_id
            fname_set_id = fname_match.group("set")
            try:
                fname_order = int(fname_match.group("nn"))
            except (TypeError, ValueError):
                fname_order = None

        # Parse mirror front matter if present.
        allow_statusless = artifact_type in ("research", "walkthroughs", "roadmaps")
        mirror: Optional[Dict[str, Any]] = None
        try:
            mirror = artifact_meta.parse_artifact_mirror(
                md_text, allow_statusless=allow_statusless
            )
        except ValueError:
            mirror = None

        legacy_fields = _parse_legacy_header_fields(md_text)

        # Determine canonical artifact ID.
        resolved_id: Optional[str] = None
        if mirror is not None and artifact_core.is_valid_artifact_id(
            mirror.get("id", "")
        ):
            resolved_id = str(mirror["id"])
        elif fname_id6 is not None:
            resolved_id = fname_id6
        else:
            legacy_id = legacy_fields.get("id", "").strip().strip("`")
            if artifact_core.is_valid_artifact_id(legacy_id):
                resolved_id = legacy_id
            elif artifact_type == "prompts":
                resolved_id = _extract_prompt_comment_id(md_text)

        if resolved_id is None:
            continue

        # Authoritative post-cutover metadata replay from meta/<id>.jsonl when present.
        state: Optional[artifact_meta.State] = None
        meta_rel = meta_paths.get(resolved_id)
        if meta_rel is not None:
            meta_bytes = blobs.get(f"{commit_hash}:{meta_rel}")
            if meta_bytes is not None:
                meta_text = meta_bytes.decode("utf-8", errors="replace")
                meta_lines = [
                    ln for ln in meta_text.splitlines(keepends=True) if ln.strip()
                ]
                if meta_lines:
                    try:
                        state, _, _, _ = artifact_meta.replay(
                            resolved_id, meta_type, meta_lines
                        )
                    except ValueError:
                        state = None

        if state is not None:
            status = state.status
            set_id = (
                state.set_id
                or (
                    str(state.fields["set"])
                    if isinstance(state.fields.get("set"), str)
                    and state.fields.get("set")
                    else None
                )
                or fname_set_id
            )
            order_val: Optional[int] = state.order_nn
            if order_val is None:
                raw_order = state.fields.get("order")
                if isinstance(raw_order, int) and not isinstance(raw_order, bool):
                    order_val = raw_order
                else:
                    order_val = fname_order
            raw_role = state.fields.get("plan_role")
            plan_role = (
                str(raw_role) if isinstance(raw_role, str) and raw_role else None
            )
            raw_title = state.title or state.fields.get("title")
            title = (
                str(raw_title).strip()
                if isinstance(raw_title, str) and raw_title.strip()
                else _extract_md_title(md_text, artifact_type)
            )
            raw_prio = state.fields.get("priority")
            priority = str(raw_prio) if isinstance(raw_prio, str) and raw_prio else None
            item_deps = _extract_item_deps_from_meta(
                state.fields.get("item_dependencies")
            )
        else:
            # Fallback to mirror front matter + legacy header bullets.
            status = (
                str(mirror["status"])
                if mirror is not None and mirror.get("status")
                else (legacy_fields.get("status") or bucket)
            )
            set_id = legacy_fields.get("set") or fname_set_id
            order_val = fname_order
            if "order" in legacy_fields:
                try:
                    order_val = int(legacy_fields["order"])
                except ValueError:
                    pass
            plan_role = (
                legacy_fields.get("plan-role") or legacy_fields.get("kind") or None
            )
            title = _extract_md_title(md_text, artifact_type)
            priority = legacy_fields.get("priority") or None
            item_deps = _split_item_deps_str(legacy_fields.get("item-dependencies", ""))

        artifacts.append(
            PeerArtifact(
                id6=resolved_id,
                artifact_type=artifact_type,
                rel_path=rel_path,
                bucket=bucket,
                status=status,
                set_id=set_id,
                order=order_val,
                plan_role=plan_role,
                title=title,
                priority=priority,
                item_dependencies=item_deps,
            )
        )

    artifacts.sort(key=lambda a: (a.rel_path, a.id6))
    by_id_mut: Dict[str, List[PeerArtifact]] = {}
    for art in artifacts:
        by_id_mut.setdefault(art.id6, []).append(art)
    by_id = {k: tuple(v) for k, v in by_id_mut.items()}

    return PeerInventory(
        peer_root=peer_path,
        ref_name=ref_name,
        commit_hash=commit_hash,
        records_rel=rec_norm,
        artifacts=tuple(artifacts),
        by_id=by_id,
    )


def read_peer_plan_status_at_ref(
    peer_root: Union[str, Path],
    ref_name: str,
    records_rel: str,
    id6: str,
) -> Optional[PeerArtifact]:
    """Return the plan ``PeerArtifact`` for ``id6`` at ``ref_name``, or ``None`` if absent."""
    inv = inventory_peer_at_ref(peer_root, ref_name, records_rel=records_rel)
    for art in inv.by_id.get(id6, ()):
        if art.artifact_type == "plans":
            return art
    return None
