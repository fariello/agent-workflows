"""AW layout migration, rollback, and conservative uninstall (IPD 20260810-awphysical-07).

This module implements layout migration planning, versioned transaction state machines,
single-writer locking, preflight revalidation, phase-scoped copy & byte/hash verification,
atomic single-authoritative policy switching, legacy source retention, Git-boundary delta plans,
idempotent status/resume/rollback, and post-retention cleanup gating.

Invariants:
- PRE-MOVE GATING: Probes writability, space, clean git state, and source file hashes before copying.
- SINGLE AUTHORITATIVE WRITER: Dual-write strictly forbidden; single writer lock enforced.
- ATOMIC SWITCH: Policy switch written LAST with durable switch receipt.
- RETENTION: Legacy sources preserved read-only after cutover; cleanup is separate and preview-first.
- GIT BOUNDARIES: Separate deltas for target, companion, and source repositories.
"""

from __future__ import annotations

import base64
import fnmatch
import hashlib
import json
import os
import shutil
import subprocess
import tarfile
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

from agent_workflows.project_context import resolve_project_context
from agent_workflows.project_schema import LogicalRoot, PrecedenceLevel
from agent_workflows import layout_inventory as inv_mod


class MigrationError(Exception):
    """Base exception for layout migration failures."""

    pass


class PreflightGateError(MigrationError):
    """Raised when destination writability, capacity, or git preflight checks fail."""

    pass


class TransactionLockError(MigrationError):
    """Raised when writer lock cannot be acquired or is held by another process."""

    pass


class StaleInputError(MigrationError):
    """Raised when frozen inventory, map, policy, or git state has changed."""

    pass


class VerificationError(MigrationError):
    """Raised when copied file hash verification fails."""

    pass


class SwitchError(MigrationError):
    """Raised when authoritative policy switch fails."""

    pass


class CleanupError(MigrationError):
    """Raised when cleanup is attempted invalidly or on modified/foreign items."""

    pass


@dataclass
class MigrationItem:
    source_path: str
    target_root: str
    target_relpath: str
    status: str  # "managed", "unchanged", "drifted", "unknown"
    action: str  # "copy", "move", "preserve", "skip"


@dataclass
class MigrationPlan:
    project_id: str
    source_backend: str
    target_backend: str
    required_bytes: int
    available_bytes: int
    items: List[MigrationItem]
    is_valid: bool
    error_message: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "project_id": self.project_id,
            "source_backend": self.source_backend,
            "target_backend": self.target_backend,
            "required_bytes": self.required_bytes,
            "available_bytes": self.available_bytes,
            "is_valid": self.is_valid,
            "error_message": self.error_message,
            "items": [asdict(item) for item in self.items],
        }


def _sha256_file(path: Path) -> str:
    """Return SHA-256 digest of a file."""
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _sha256_str(data: str) -> str:
    """Return SHA-256 digest of a string."""
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


# --------------------------------------------------------------------------------------
# Optional rename-on-migrate to the uniform .type.md grammar (backlog 20vuh-vod92 / awnaming OQ-02).
# --------------------------------------------------------------------------------------

# The record SUB-TYPE (the `records/<subtype>/...` segment) -> its filename type facet. comms and
# research are DOCUMENTED EXCEPTIONS (routing-named / `.<model>.<kind>.md`) and are absent here, so
# they are never faceted. Non-durable basenames (README/INDEX/STATUS) are also skipped.
_RECORD_SUBTYPE_FACET = {
    "plans": "ipd",
    "specs": "spec",
    "walkthroughs": "walkthrough",
    "roadmaps": "roadmap",
    "backlog": "backlog",
    "prompts": "prompt",
    "prompt-library": "prompt",
}
_NON_DURABLE_BASENAMES = frozenset(("README.md", "INDEX.md", "STATUS.md"))


def _unknown_owner_hint(
    inventory_doc: Dict[str, Any], errors: List[Dict[str, Any]]
) -> str:
    """Name the TOP-LEVEL repo paths behind any unknown-owner refusal and how to proceed.

    The raw error list names every descendant of an unrecognized directory, which buries the one
    path an operator has to act on. Collapse them to their shallowest repo-relative paths.
    """

    ids = {e.get("item_id") for e in errors if e.get("rule") == "unknown-owner"}
    if not ids:
        return ""
    paths = sorted(
        {
            str(i.get("repo_relpath") or "")
            for i in inventory_doc.get("items", [])
            if i.get("item_id") in ids and i.get("repo_relpath")
        }
    )
    top: List[str] = []
    for p in paths:
        if not any(p == t or p.startswith(t + "/") for t in top):
            top.append(p)
    if not top:
        return ""
    return (
        "\nUnrecognized path(s) the migration does not know how to classify: "
        + ", ".join(top)
        + ". Nothing was changed. Move or remove them (or report them as a bug if the "
        "toolkit created them), then re-run 'aw migrate-layout'."
    )


def _grammar_facet_for(
    destination_relpath: str, destination_root_class: str
) -> Optional[str]:
    """Return the `.type` facet (no dot) for a migrated record, or None to leave the name bare.

    Only `records`-class items are eligible; the sub-type is parsed from the `records/<subtype>/`
    segment of ``destination_relpath``. comms/research sub-types (absent from the map) and
    non-durable basenames are left bare.
    """

    if destination_root_class != "records":
        return None
    rel = destination_relpath.lstrip("/")
    if not (rel == "records" or rel.startswith("records/")):
        return None
    parts = rel.split("/")
    if len(parts) < 2:
        return None
    subtype = parts[1]
    return _RECORD_SUBTYPE_FACET.get(subtype)


def _apply_grammar_facet(dst_p: Path, facet: Optional[str]) -> Path:
    """Append `.<facet>` before `.md` unless the name is non-durable or already carries that facet.

    Idempotent: a name that already ends in `.<facet>.md` is returned unchanged.
    """

    if facet is None:
        return dst_p
    name = dst_p.name
    if name in _NON_DURABLE_BASENAMES or not name.endswith(".md"):
        return dst_p
    if name.endswith(f".{facet}.md"):
        return dst_p
    return dst_p.with_name(name[: -len(".md")] + f".{facet}.md")


def _run_git(repo_path: Path, args: List[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        _gch_lockfree(["-C", str(repo_path), *args]),
        check=False,
        capture_output=True,
        text=True,
    )


def _skills_prefix() -> str:
    """Return the shared skills directory prefix, from its ONE authority in `engine`.

    Imported lazily (inside the function) rather than at module import time to keep this
    module's import graph unchanged: `engine` is a large module and the leftover predicate is
    the only thing here that needs the constant. Read from `engine.SKILLS_DIR` rather than
    re-spelling `.agents/skills`, so a future relocation of the skills directory moves this
    guard with it instead of silently unprotecting the new location.
    """
    from agent_workflows import engine as _engine

    return _engine.SKILLS_DIR.strip("/").replace("\\", "/")


def is_stale_tool_litter(repo_path: Path | str, rel: Path | str) -> bool:
    """Pure predicate: True iff `rel` is untracked stale-tool litter under `.agents/workflows/` (IPD 43yum-bod91).

    Matches:
    - *.pyc / *.pyo files
    - any path with '__pycache__' in its parts
    - an emptied *tools* directory skeleton
    All strictly restricted to under `.agents/workflows/`.

    Never matches:
    - any git-tracked path (tracked material is never litter)
    - paths outside `.agents/workflows/`
    - local or untracked safety lanes (`/local/`, `untracked`)
    - non-litter files (e.g. .py source files, .md docs) or non-empty tool dirs holding real files
    """

    repo = Path(repo_path)
    rel_str = str(rel).replace("\\", "/").strip("/")
    if not (rel_str == ".agents/workflows" or rel_str.startswith(".agents/workflows/")):
        return False

    # Never touch local or untracked safety lanes
    if (
        "/local/" in f"/{rel_str}"
        or rel_str.endswith("/local")
        or "untracked" in rel_str
    ):
        return False

    # PRIMARY signal: only UNTRACKED paths can be litter. Tracked paths are never litter.
    proc = _run_git(repo, ["ls-files", "--error-unmatch", "--", rel_str])
    if proc.returncode == 0:
        return False

    p = Path(rel_str)
    parts = p.parts

    # File-based litter: __pycache__ in parts or .pyc/.pyo extension
    if "__pycache__" in parts or rel_str.endswith((".pyc", ".pyo")):
        return True

    # Emptied *tools* directory skeleton
    target = repo / rel_str
    if any(fnmatch.fnmatch(part, "*tools*") for part in parts):
        if target.is_dir():
            # Check if directory contains any non-litter files
            for sub in target.rglob("*"):
                if sub.is_file() or sub.is_symlink():
                    sub_rel = sub.relative_to(repo).as_posix()
                    # If it contains a non-pyc/non-pycache file or a tracked file, not emptied
                    if not (
                        sub.suffix in (".pyc", ".pyo") or "__pycache__" in sub.parts
                    ):
                        return False
                    if (
                        _run_git(
                            repo, ["ls-files", "--error-unmatch", "--", sub_rel]
                        ).returncode
                        == 0
                    ):
                        return False
            return True
        elif not target.exists() and (
            rel_str.endswith("tools") or "tools" in parts[-1]
        ):
            return True

    return False


class MigrationManager:
    """Manages transactional layout migration, status, resume, rollback, and cleanup."""

    SCHEMA_VERSION = 1

    def __init__(self, target_repo: str, aw_home: Optional[str] = None):
        self.target_repo = os.path.abspath(target_repo)
        self.aw_home = aw_home
        self.ctx = resolve_project_context(
            target_repo=self.target_repo, aw_home=self.aw_home
        )

        # Paths under target_repo
        self.aw_dir = Path(self.target_repo) / ".aw"
        self.system_dir = self.aw_dir / "system"
        self.config_dir = self.aw_dir / "config"
        self.durable_state_dir = self.aw_dir / "state" / "durable"
        self.runtime_state_dir = self.aw_dir / "state" / "runtime"
        self.records_dir = self.aw_dir / "records"
        self.workflow_artifacts_dir = self.aw_dir / "workflow-artifacts"

        # Durable & Runtime transaction artifacts (Spec 4.1 Table 4.1)
        self.transaction_file = (
            self.runtime_state_dir / "transactions" / "migration_transaction.json"
        )
        self.lock_file = self.runtime_state_dir / "locks" / "migration_writer.lock"
        self.switch_receipt_file = (
            self.durable_state_dir / "migrations" / "switch_receipt.json"
        )
        self.retention_manifest_file = (
            self.durable_state_dir / "migrations" / "retention_manifest.json"
        )

    def plan_migration(self, target_backend: str) -> MigrationPlan:
        """Create a dry-run migration plan with preflight writability & capacity gating."""
        source_backend = self.ctx.records_backend
        current_records = Path(self.ctx.logical_roots[LogicalRoot.RECORDS.value])

        items: List[MigrationItem] = []
        total_bytes = 0

        if current_records.exists():
            for root, _, files in os.walk(current_records):
                for f in files:
                    src_p = Path(root) / f
                    size = src_p.stat().st_size
                    total_bytes += size
                    rel = src_p.relative_to(current_records)
                    items.append(
                        MigrationItem(
                            source_path=str(src_p),
                            target_root=target_backend,
                            target_relpath=str(rel),
                            status="managed",
                            action="copy",
                        )
                    )

        stat = shutil.disk_usage(self.target_repo)
        avail = stat.free
        required = total_bytes + 1024 * 1024  # 1MB overhead

        is_valid = True
        err_msg = None
        if avail < required:
            is_valid = False
            err_msg = f"Insufficient disk space: required {required} bytes, available {avail} bytes."

        if self.aw_dir.exists() and not os.access(self.aw_dir, os.W_OK):
            is_valid = False
            err_msg = f"Target directory is not writable: {self.aw_dir}"

        return MigrationPlan(
            project_id=self.ctx.project_id,
            source_backend=source_backend,
            target_backend=target_backend,
            required_bytes=required,
            available_bytes=avail,
            items=items,
            is_valid=is_valid,
            error_message=err_msg,
        )

    def generate_git_staging_plans(
        self, items: List[Dict[str, Any]]
    ) -> Dict[str, Dict[str, Any]]:
        """Generate separate target, companion, and source Git staging plans (E-06)."""
        plans: Dict[str, Dict[str, Any]] = {
            "target": {"owner": "target", "staged_paths": [], "index_clean": True},
            "companion": {
                "owner": "companion",
                "staged_paths": [],
                "index_clean": True,
            },
            "source": {"owner": "source", "staged_paths": [], "index_clean": True},
        }
        for item in items:
            owner = item.get("git_owner") or item.get("owner") or "target"
            if owner not in plans:
                owner = "target"
            dst_rel = item.get("destination_relpath") or item.get("target_relpath")
            if dst_rel:
                plans[owner]["staged_paths"].append(dst_rel)
        return plans

    # ------------------------------------------------------------------
    # Move-not-copy helpers (IPD 56feg-jit32, awphysical Order 14)
    # ------------------------------------------------------------------

    def _records_root_for_backend(self, target_backend: str) -> Path:
        """Resolve the records root for the backend being MIGRATED TO (not the pre-migration
        context default). `repository` -> <target>/.aw/records; `home` -> the AW_HOME projects
        records root; `companion` -> the companion repo's .aw/records.
        """

        if target_backend == "repository":
            return self.records_dir  # <target>/.aw/records
        # home / companion: use the resolved logical root (context reflects these when the
        # policy selects them). Fall back to the target records dir if unresolved.
        try:
            return Path(self.ctx.logical_roots[LogicalRoot.RECORDS.value])
        except (KeyError, TypeError):
            return self.records_dir

    def _resolve_destination_path(
        self, destination_relpath: str, target_backend: str = "repository"
    ) -> Path:
        """Map a map-item destination_relpath to its RESOLVED on-disk destination.

        The `records/` class resolves to the records root for the TARGET backend being
        migrated to (repository -> <target>/.aw/records; companion -> the companion repo's
        .aw/records; home -> <AW_HOME>/projects/<id>/.aw/records). All other classes
        (system/config/state) stay under the target's `.aw/`. For the `repository` backend
        the records root IS `<target>/.aw/records`, identical to the historical
        `self.aw_dir / destination_relpath`, so existing behavior is unchanged.
        """

        rel = destination_relpath.lstrip("/")
        if rel == "records" or rel.startswith("records/"):
            records_root = self._records_root_for_backend(target_backend)
            sub = rel[len("records") :].lstrip("/")
            return records_root / sub if sub else records_root
        return self.aw_dir / rel

    def _is_within(self, path: Path, root: Path) -> bool:
        """True when `path` is inside `root` (both resolved)."""
        try:
            path.resolve().relative_to(root.resolve())
            return True
        except (ValueError, OSError):
            return False

    def _git_toplevel(self, path: Path) -> Optional[Path]:
        """Return the git work-tree top-level containing `path`, or None."""
        probe = path if path.is_dir() else path.parent
        proc = _run_git(probe, ["rev-parse", "--show-toplevel"])
        if proc.returncode == 0 and proc.stdout.strip():
            return Path(proc.stdout.strip()).resolve()
        return None

    def _guard_preexisting_destination(self, src_p: Path, dst_p: Path) -> None:
        """Ensure dst_p parent exists and fail closed on non-identical pre-existing content."""
        dst_p.parent.mkdir(parents=True, exist_ok=True)
        # FAIL-CLOSED on a FOREIGN pre-existing destination (IPD awretrofit Order 04, M01/E-04).
        # In a normal run the destination is freshly computed and empty; a THIS-transaction dedup
        # twin is handled earlier in the move loop (dest_seen), and an already-journaled item is
        # skipped on resume. So if we reach here and the destination already holds content, it is
        # content this migration did NOT create - refuse to clobber it and surface a conflict,
        # rather than the previous unconditional rmtree/unlink (which could destroy hand-migrated
        # or foreign data). A hash-identical file is the one safe exception (idempotent re-move).
        if dst_p.exists() or dst_p.is_symlink():
            safe_identical = (
                dst_p.is_file()
                and not dst_p.is_symlink()
                and src_p.is_file()
                and not src_p.is_symlink()
                and _sha256_file(dst_p) == _sha256_file(src_p)
            )
            if not safe_identical:
                raise MigrationError(
                    f"Refusing to overwrite a pre-existing destination this migration did not "
                    f"create: {dst_p}. Resolve the conflict (remove/rename it) and re-run; "
                    f"the migration will not destroy foreign content."
                )
            if dst_p.is_dir() and not dst_p.is_symlink():
                shutil.rmtree(dst_p)
            else:
                dst_p.unlink()

    def _perform_move(self, src_p: Path, dst_p: Path, was_tracked: bool) -> None:
        """Relocate src_p -> dst_p as a MOVE (no retained twin), honoring git tracking.

        - Same git work tree + tracked: `git mv` (preserves history, stages the rename);
          on failure falls back to filesystem rename + `git rm --cached src` + `git add dst`.
        - Cross work tree (companion/home) + tracked: filesystem move, then a TWO-INDEX
          stage - `git rm --cached` the source in the TARGET index and `git add` the
          destination in the DESTINATION repo's index (a home destination outside any repo
          just leaves the moved file untracked).
        - Untracked (either case): plain filesystem move.
        Symlinks are moved as links (never dereferenced).
        """

        self._guard_preexisting_destination(src_p, dst_p)

        target_top = Path(self.target_repo).resolve()
        src_top = self._git_toplevel(src_p)
        dst_top = self._git_toplevel(dst_p)
        same_tree = (
            was_tracked
            and src_top is not None
            and dst_top is not None
            and src_top == dst_top
        )

        if same_tree:
            assert src_top is not None
            proc = _run_git(src_top, ["mv", "--", str(src_p), str(dst_p)])
            if proc.returncode == 0:
                return
            # Fall back to a manual move that still records the rename in the index.
            self._raw_move(src_p, dst_p)
            _run_git(src_top, ["rm", "--cached", "--", str(src_p)])
            _run_git(src_top, ["add", "--", str(dst_p)])
            return

        # Untracked, or a cross-work-tree (companion/home) destination.
        self._raw_move(src_p, dst_p)
        if was_tracked:
            # Record the removal in the source index; stage the addition in the
            # destination repo's index (if the destination lives in a git work tree).
            rm_top = src_top if src_top is not None else target_top
            _run_git(rm_top, ["rm", "--cached", "--", str(src_p)])
            if dst_top is not None:
                _run_git(dst_top, ["add", "--", str(dst_p)])

    def _perform_move_untracked(
        self, src_p: Path, dst_p: Path, was_tracked: bool
    ) -> None:
        """Relocate src_p -> dst_p as an untracked file, removing tracked src_p from git index.

        Used for gitignored destination classes such as ``workflow-artifacts`` (D92):
        enforces the same fail-closed pre-existing destination guard as ``_perform_move``,
        moves ``src_p`` on disk without staging ``dst_p``, and runs ``git rm --cached``
        on ``src_p`` when ``was_tracked`` is True.
        """
        self._guard_preexisting_destination(src_p, dst_p)
        target_top = Path(self.target_repo).resolve()
        src_top = self._git_toplevel(src_p)
        self._raw_move(src_p, dst_p)
        if was_tracked:
            rm_top = src_top if src_top is not None else target_top
            _run_git(rm_top, ["rm", "--cached", "--", str(src_p)])

    def _restore_tracked_source(self, target_top: Path, src_p: Path) -> None:
        """Restore a tracked source path to the git index during rollback.

        Falls back to ``git reset --quiet HEAD -- <src_p>`` when ``git add`` fails
        (for example when a legacy root ``.gitignore`` ignores ``workflow-artifacts/``
        while the file was force-tracked in ``HEAD``).
        """
        proc = _run_git(target_top, ["add", "--", str(src_p)])
        if proc.returncode != 0:
            _run_git(target_top, ["reset", "--quiet", "HEAD", "--", str(src_p)])

    @staticmethod
    def _raw_move(src_p: Path, dst_p: Path) -> None:
        """Filesystem move that preserves symlinks (never dereferences)."""
        if src_p.is_symlink():
            link_target = os.readlink(src_p)
            os.symlink(link_target, dst_p)
            src_p.unlink()
        else:
            shutil.move(str(src_p), str(dst_p))

    def _relocate_legacy_untracked_lanes(
        self, target_backend: str
    ) -> List[Dict[str, str]]:
        """Move legacy `.agents/{prompts,comms}/untracked/` entries into the canonical records root.

        Performs non-clobbering filesystem moves via ``_raw_move`` (never ``git mv`` or ``git add``)
        and prunes emptied real legacy directories bottom-up. Leaves `.agents/{prompts,comms}/local/`
        untouched.
        """
        records_root = self._records_root_for_backend(target_backend)
        repo_path = Path(self.target_repo)
        lanes = (
            ("prompts", repo_path / ".agents" / "prompts" / "untracked"),
            ("comms", repo_path / ".agents" / "comms" / "untracked"),
        )
        relocations: List[Dict[str, str]] = []
        processed_any_lane = False

        for lane_name, src_lane in lanes:
            if src_lane.is_symlink() or not src_lane.is_dir():
                continue
            processed_any_lane = True
            dst_lane = records_root / lane_name / "untracked"

            for dirpath, dirnames, filenames in os.walk(src_lane, followlinks=False):
                root_p = Path(dirpath)
                dirnames.sort()
                dir_symlinks: List[str] = []
                real_dirs: List[str] = []
                for dname in dirnames:
                    if (root_p / dname).is_symlink():
                        dir_symlinks.append(dname)
                    else:
                        real_dirs.append(dname)
                dirnames[:] = real_dirs

                candidates = sorted(dir_symlinks + sorted(filenames))
                for name in candidates:
                    src_item = root_p / name
                    rel_item = src_item.relative_to(src_lane)
                    dst_item = dst_lane / rel_item

                    # Non-clobbering: skip if any ancestor from dst_lane through dst_item.parent
                    # (inclusive) already exists as a non-directory (file or symlink), or if
                    # dst_item itself already exists or is a symlink.
                    ancestors: List[Path] = [dst_lane]
                    cur = dst_lane
                    for part in rel_item.parent.parts:
                        cur = cur / part
                        ancestors.append(cur)
                    if any(
                        anc.is_symlink() or (anc.exists() and not anc.is_dir())
                        for anc in ancestors
                    ):
                        continue
                    if dst_item.exists() or dst_item.is_symlink():
                        continue

                    dst_item.parent.mkdir(parents=True, exist_ok=True)
                    self._raw_move(src_item, dst_item)
                    relocations.append(
                        {"source": str(src_item), "destination": str(dst_item)}
                    )

            # Prune emptied real directories bottom-up inside src_lane, then src_lane itself,
            # then src_lane.parent (.agents/prompts or .agents/comms).
            for dirpath, _dirnames, _filenames in os.walk(
                src_lane, topdown=False, followlinks=False
            ):
                d = Path(dirpath)
                if not d.is_symlink() and d.is_dir():
                    try:
                        if not any(d.iterdir()):
                            d.rmdir()
                    except OSError:
                        pass
            lane_parent = src_lane.parent
            if not lane_parent.is_symlink() and lane_parent.is_dir():
                try:
                    if not any(lane_parent.iterdir()):
                        lane_parent.rmdir()
                except OSError:
                    pass

        if processed_any_lane:
            agents_root = repo_path / ".agents"
            if not agents_root.is_symlink() and agents_root.is_dir():
                try:
                    if not any(agents_root.iterdir()):
                        agents_root.rmdir()
                except OSError:
                    pass

        return relocations

    def _rollback_untracked_lane_relocations(
        self,
        entries: List[Dict[str, str]],
        target_backend: str,
        *,
        prune_above_untracked: bool,
    ) -> None:
        """Reverse recorded legacy untracked-lane moves and prune emptied destination directories."""
        if not entries:
            return
        records_root = self._records_root_for_backend(target_backend)
        lane_untracked_roots = tuple(
            records_root / lane_name / "untracked" for lane_name in ("prompts", "comms")
        )
        records_inside_aw = (
            self._is_within(records_root, self.aw_dir)
            and records_root.resolve() != self.aw_dir.resolve()
        )
        for entry in reversed(entries):
            src_p = Path(entry["source"])
            dst_p = Path(entry["destination"])
            if not (dst_p.exists() or dst_p.is_symlink()):
                continue
            if src_p.exists() or src_p.is_symlink():
                continue
            lane_untracked_root: Optional[Path] = None
            for cand in lane_untracked_roots:
                if self._is_within(dst_p.parent, cand):
                    lane_untracked_root = cand
                    break
            src_p.parent.mkdir(parents=True, exist_ok=True)
            self._raw_move(dst_p, src_p)
            if lane_untracked_root is None:
                continue
            if prune_above_untracked:
                stop_root = (
                    records_root if records_inside_aw else lane_untracked_root.parent
                )
            else:
                stop_root = lane_untracked_root
            try:
                stop_resolved = stop_root.resolve()
            except OSError:
                continue
            parent = dst_p.parent
            while True:
                try:
                    parent_resolved = parent.resolve()
                except OSError:
                    break
                if not (
                    parent_resolved == stop_resolved
                    or self._is_within(parent_resolved, stop_resolved)
                ):
                    break
                if parent.is_symlink() or not parent.is_dir():
                    break
                try:
                    if any(parent.iterdir()):
                        break
                    parent.rmdir()
                except OSError:
                    break
                if parent_resolved == stop_resolved or parent == parent.parent:
                    break
                parent = parent.parent

    # ------------------------------------------------------------------
    # Post-move usability pass: plan Ids, .aw/.gitignore, summary, commit set
    # ------------------------------------------------------------------

    def _moved_plan_files(self, tx_data: Dict[str, Any]) -> List[Path]:
        """Every NON-TERMINAL plan document this transaction MOVED or that sits in plans_root."""

        records_root = self._records_root_for_backend(
            tx_data.get("target_backend", "repository")
        )
        plans_root = records_root / "plans"
        seen: set[Path] = set()
        out: List[Path] = []

        def _is_non_terminal_plan(p: Path) -> bool:
            return (
                p.suffix == ".md"
                and p.name not in _NON_DURABLE_BASENAMES
                and self._is_within(p, plans_root)
                # A terminal plan records finished history and is never rewritten; only a plan
                # that can still be begun or finalized needs an Id (and the lifecycle verbs read
                # terminal plans through the legacy short-circuit, which needs none).
                and not any(
                    self._is_within(p, plans_root / d)
                    for d in ("executed", "superseded", "not-executed")
                )
                and p.is_file()
                and not p.is_symlink()
            )

        for e in tx_data.get("move_journal", []):
            if e.get("action") != "move":
                continue
            dst = Path(e["destination"])
            if _is_non_terminal_plan(dst) and dst not in seen:
                seen.add(dst)
                out.append(dst)

        if plans_root.is_dir():
            for p in sorted(plans_root.rglob("*.md")):
                if _is_non_terminal_plan(p) and p not in seen:
                    seen.add(p)
                    out.append(p)
        return out

    def _backfill_plan_ids(self, tx_data: Dict[str, Any]) -> List[Dict[str, str]]:
        """Mint a repository-unique `- Id:` into every moved plan that lacks one.

        Every lifecycle verb (`aw ipd begin`, `aw ipd finalize`, `aw ipd set executed`) refuses a
        plan without an Id, and plans written before the id6 scheme never had one, so without this
        a migrated repo's plans can be listed but never transitioned. Delegates to the same writer
        `aw ipd sync` uses, so both routes place the line identically. Journaled as
        `{path, id6}` so rollback can remove exactly the line it added.
        """

        from agent_workflows import ipd_authoring as _authoring

        written = _authoring.backfill_plan_ids(
            self._moved_plan_files(tx_data), Path(self.target_repo)
        )
        return [{"path": str(p), "id6": id6} for p, id6 in written]

    def _ensure_gitignore(self, target_backend: str) -> Dict[str, Any]:
        """Ensure the framework-owned `.aw/.gitignore` exists and carries standard ignore rules.

        Delegates to engine._ensure_aw_gitignore so that both a fresh file and an existing
        file carry the standard ignore rules (including state, layout artifacts, run artifacts,
        and generated INDEX manifests). Returns {path, written, created}; rollback removes
        a file this created.
        """

        from agent_workflows import engine as _engine

        gi = self.aw_dir / ".gitignore"
        existed_before = gi.exists() or gi.is_symlink()
        repo_path = Path(self.target_repo)
        try:
            wrote = _engine._ensure_aw_gitignore(repo_path)
        except OSError:
            return {"path": str(gi), "written": False, "created": False}
        if gi.is_file() and self._git_toplevel(repo_path) is not None:
            if (
                _run_git(repo_path, ["check-ignore", "-q", "--", str(gi)]).returncode
                != 0
            ):
                _run_git(repo_path, ["add", "--", str(gi)])
        return {
            "path": str(gi),
            "written": wrote,
            "created": not existed_before and wrote,
        }

    def _stamp_cutovers(self) -> Dict[str, Any]:
        """Stamp the repository's feature cutovers (legacyfin `60vux-heg35` E-02).

        A migrated repo's existing plans predate every feature this toolkit added since they were
        written, so the boundary must be recorded NOW: without it `config.plan_predates_cutover`
        fails closed and every legacy plan would be judged by today's begin-receipt and plan-format
        rules. Reuses the installer's own stamper, which never overwrites an existing date.
        `project.json` is created (as `{}` plus cutovers) only when absent, and that creation is
        journaled so rollback can remove it.
        """

        from agent_workflows import config as _config
        from agent_workflows.project_schema import migrate_legacy_config

        project_file = self.config_dir / "project.json"
        created = False
        if not project_file.exists():
            # Creating project.json makes it the Level-3 policy source and SHADOWS the legacy
            # config.json this migration just wrote (`resolve_project_context` reads the first file
            # that exists). So seed it with exactly the portable policy the loader would have derived
            # from config.json (`migrate_legacy_config`), and the resolved policy is unchanged.
            legacy: Dict[str, Any] = {}
            cfg = self.config_dir / "config.json"
            if cfg.is_file():
                try:
                    loaded = json.loads(cfg.read_text(encoding="utf-8"))
                    if isinstance(loaded, dict):
                        legacy = loaded
                except (OSError, ValueError):
                    legacy = {}
            try:
                portable, _local = migrate_legacy_config(legacy)
                self.config_dir.mkdir(parents=True, exist_ok=True)
                project_file.write_text(
                    json.dumps(portable, indent=2) + "\n", encoding="utf-8"
                )
                created = True
            except (OSError, ValueError):
                return {"path": str(project_file), "created": False, "cutovers": {}}
        try:
            cut = _config.sync_cutovers_on_install(Path(self.target_repo))
        except Exception:
            cut = {}
        return {"path": str(project_file), "created": created, "cutovers": cut}

    def summarize(self, tx_data: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """A human-sized account of what a completed transaction changed on disk.

        Groups the moves by legacy root -> new root so the operator can see the shape of the
        change (for example `.agents/plans -> .aw/records/plans: 120`) instead of a bare total.
        """

        tx = tx_data if tx_data is not None else (self._load_transaction() or {})
        repo = Path(self.target_repo)

        def _short(p: str) -> str:
            path = Path(p)
            try:
                rel = path.resolve().relative_to(repo.resolve()).as_posix()
            except (ValueError, OSError):
                return str(path)
            parts = rel.split("/")
            # Keep the meaningful prefix: `.agents/plans`, `.aw/records/plans`, `workflow-artifacts`.
            depth = (
                3
                if parts[:2]
                in (
                    [".aw", "records"],
                    [".agents", "docs"],
                )
                else 2
            )
            return "/".join(parts[:depth])

        groups: Dict[str, int] = {}
        moved = renamed = dedup = 0
        for e in tx.get("move_journal", []):
            if e.get("action") == "dedup-remove":
                dedup += 1
                continue
            moved += 1
            key = f"{_short(e['source'])} -> {_short(e['destination'])}"
            groups[key] = groups.get(key, 0) + 1
            if Path(e["source"]).name != Path(e["destination"]).name:
                renamed += 1
        leftovers = tx.get("leftover_disposition", {}) or {}
        return {
            "transaction_id": tx.get("transaction_id"),
            "status": tx.get("status"),
            "target_backend": tx.get("target_backend"),
            "moved": moved,
            "renamed": renamed,
            "dedup_removed": dedup,
            "groups": dict(sorted(groups.items(), key=lambda kv: (-kv[1], kv[0]))),
            "ids_backfilled": len(tx.get("id_backfill", []) or []),
            "gitignore_written": bool(
                (tx.get("gitignore_written") or {}).get("written")
            ),
            "cutovers_stamped": sorted(
                ((tx.get("cutovers_stamped") or {}).get("cutovers") or {}).keys()
            ),
            "leftovers": {
                "disposition": leftovers.get("disposition"),
                "count": len(leftovers.get("leftovers", []) or []),
                "removed": len(leftovers.get("removed", []) or []),
            },
        }

    def commit_paths(self, tx_data: Optional[Dict[str, Any]] = None) -> List[str]:
        """The repo-relative FILE paths this transaction changed in the TARGET repository.

        Only content git already tracked is offered: a moved file that was untracked before the
        migration stays untracked, because committing it would publish something the operator had
        chosen not to track. Destinations outside the target repo (home/companion backends) are
        excluded; they live in a different index.
        """

        tx = tx_data if tx_data is not None else (self._load_transaction() or {})
        repo = Path(self.target_repo).resolve()
        out: List[str] = []

        def _add(p: str) -> None:
            try:
                rel = Path(p).resolve().relative_to(repo).as_posix()
            except (ValueError, OSError):
                return
            if rel not in out:
                out.append(rel)

        for e in tx.get("move_journal", []):
            if not e.get("was_tracked"):
                continue
            _add(e["source"])
            if e.get("action") == "move" and not e.get("destination_untracked"):
                _add(e["destination"])
        for rel in (tx.get("leftover_disposition", {}) or {}).get("removed", []) or []:
            _add(str(repo / rel))
        for entry in tx.get("id_backfill", []) or []:
            _add(entry["path"])
        gi = tx.get("gitignore_written") or {}
        gi_path = Path(gi["path"]) if gi.get("path") else (self.aw_dir / ".gitignore")
        if gi.get("written"):
            _add(str(gi_path))
        elif gi_path.is_file():
            gi_status = _run_git(
                repo, ["status", "--porcelain", "--", ".aw/.gitignore"]
            )
            if gi_status.returncode == 0 and gi_status.stdout.strip():
                _add(str(gi_path))
        # project.json is PORTABLE policy (spec 69pev-qin86 4.2) and carries the cutovers that decide
        # which plans are legacy, so it is committed whether this run created or stamped it.
        pj = self.config_dir / "project.json"
        if (tx.get("cutovers_stamped") or {}).get("cutovers") and pj.is_file():
            _add(str(pj))
        # The records-backend policy the switch wrote. Portable (`{"records_backend": ...}`), so it
        # belongs in the repo; skipped if it somehow carries this machine's home directory.
        cfg = self.config_dir / "config.json"
        if cfg.is_file():
            try:
                home = os.path.expanduser("~")
                if home in ("~", "/") or home not in cfg.read_text(encoding="utf-8"):
                    _add(str(cfg))
            except OSError:
                pass
        return out

    # Legacy roots whose remaining (unmoved) content the leftover step governs. Host adapters
    # (.claude/.opencode/AGENTS.md/...) are preserved in place and are NOT leftovers.
    _LEGACY_LEFTOVER_ROOTS = (".agents", "workflow-artifacts")

    def _is_removable_leftover(self, rel: str) -> bool:
        """True only for a leftover that is SAFE to delete under `remove` (IPD 97huf-for50, 13cec-div54).

        Recoverability from git history is the primary safety signal (13cec-div54 E-02): `remove` deletes
        ONLY leftovers that git can give back unchanged. A candidate must exist in `HEAD` and be
        unmodified against `HEAD` in both the index and worktree. Anything UNTRACKED, IGNORED,
        locally modified, staged-never-committed, or in a repo with no HEAD commit is preserved.
        Local lanes (`/local/`, `untracked`) and `.agents/skills` are preserved unconditionally.
        """

        repo_path = Path(self.target_repo)
        norm = rel.replace("\\", "/")
        # Never remove the deliberately-local lanes or the untracked-safety convention, even if
        # some future .gitignore change made git's own state ambiguous.
        if "/local/" in f"/{norm}" or norm.endswith("/local") or "untracked" in norm:
            return False
        # NEVER remove the shared skills directory (migleftover Order 01, 26fit-coj80 E-04). It lives
        # under `.agents/` but it is NOT legacy residue: `engine.SKILLS_DIR` is the INTENDED
        # skills location for BOTH the `aw` and the legacy layout, because a skill package is
        # discovered by a host tool scanning a fixed directory, exactly like the `.opencode/` and
        # `.claude/` command shims (engine.py SKILLS_DIR / resolve_skills_dir rationale). It is
        # also git-TRACKED, which is precisely the signal the tracked-orphan rule below reads as
        # "removable", so without this guard `remove` DELETES every installed skill package and
        # breaks host skill discovery. Measured on a residue-shape fixture before this guard
        # existed: `remove` reported `.agents/skills/assess/SKILL.md` in its `removed` list and
        # left no `.agents/skills` directory at all.
        skills_prefix = _skills_prefix()
        if norm == skills_prefix or norm.startswith(skills_prefix + "/"):
            return False
        # IGNORED -> preserve (belt): check-ignore returns 0 when the path is ignored.
        if _run_git(repo_path, ["check-ignore", "-q", "--", rel]).returncode == 0:
            return False
        # PRIMARY signal: only a leftover recoverable unchanged from git history is removable
        # (13cec-div54 E-02). Must exist in HEAD (cat-file exits 0) AND be unmodified against HEAD in
        # index and worktree (diff --quiet HEAD exits 0). A repo with no HEAD commit removes nothing.
        in_head = _run_git(repo_path, ["cat-file", "-e", f"HEAD:{rel}"]).returncode == 0
        if not in_head:
            return False
        unmodified = (
            _run_git(repo_path, ["diff", "--quiet", "HEAD", "--", rel]).returncode == 0
        )
        return unmodified

    def _is_stale_tool_litter(self, rel: str) -> bool:
        """Predicate: True iff `rel` is untracked stale-tool litter under `.agents/workflows/` (IPD 43yum-bod91)."""
        return is_stale_tool_litter(self.target_repo, rel)

    def _handle_leftovers(
        self, tx_data: Dict[str, Any], leftover_disposition: str = "defer"
    ) -> Dict[str, Any]:
        """Dispose of legacy material still present after the classified moves (IPD 56feg-jit32 E-04, 43yum-bod91).

        `leftover_disposition` is one of keep | remove | defer (default defer). This is the
        non-interactive contract used by the engine + CLI flag; an interactive front-end
        (Order 16 wizard) supplies the operator's per-group choice here. `remove` deletes ONLY
        tracked, genuinely-orphaned leftovers and untracked stale-tool litter under
        `.agents/workflows/` (__pycache__/*.pyc and emptied *tools* dirs), while PRESERVING all
        other untracked/ignored/local content (IPD 97huf-for50); `defer` records leftovers for a
        later cleanup; `keep` leaves them.
        Directory pruning removes ONLY now-empty legacy directories on remove - a directory still
        holding any content (including preserved content) is never removed (never `rmtree` a root wholesale).
        """

        repo_path = Path(self.target_repo)
        leftovers: List[str] = []
        for root_name in self._LEGACY_LEFTOVER_ROOTS:
            root = repo_path / root_name
            if not root.is_dir():
                continue
            for p in sorted(root.rglob("*")):
                if p.is_file() or p.is_symlink():
                    leftovers.append(str(p.relative_to(repo_path).as_posix()))

        # Detect stale-tool litter under .agents/workflows/ (files and emptied tools dirs)
        stale_tool_litter: List[str] = []
        workflows_root = repo_path / ".agents" / "workflows"
        if workflows_root.is_dir():
            for p in sorted(workflows_root.rglob("*")):
                rel = str(p.relative_to(repo_path).as_posix())
                if self._is_stale_tool_litter(rel):
                    stale_tool_litter.append(rel)

        result: Dict[str, Any] = {
            "disposition": leftover_disposition,
            "leftovers": leftovers,
            "removed": [],
            "preserved": [],
            "stale_tool_litter": stale_tool_litter,
        }

        # Compute the candidate set that will be deleted if remove is selected (E-10, E-12).
        candidates = []
        for rel in leftovers:
            p = repo_path / rel
            if not (p.is_file() or p.is_symlink()):
                continue
            if self._is_removable_leftover(rel) or self._is_stale_tool_litter(rel):
                candidates.append(rel)

        if callable(leftover_disposition):
            leftover_disposition = str(leftover_disposition(len(candidates)))
        result["disposition"] = leftover_disposition

        if leftover_disposition == "remove":
            if candidates:
                backup_dir = self.durable_state_dir / "migrations" / "leftover-backups"
                timestamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
                tar_file = backup_dir / f"leftovers-{timestamp}.tar.gz"
                backup_ok = False
                try:
                    backup_dir.mkdir(parents=True, exist_ok=True)
                    with tarfile.open(tar_file, "w:gz", dereference=False) as tar:
                        for rel in candidates:
                            tar.add(str(repo_path / rel), arcname=rel, recursive=False)
                    with tarfile.open(tar_file, "r:gz") as tar:
                        members = tar.getmembers()
                        if len(members) == len(candidates):
                            backup_ok = True
                        else:
                            result["backup_error"] = (
                                f"Backup count mismatch: expected {len(candidates)}, got {len(members)}"
                            )
                except (OSError, tarfile.TarError) as exc:
                    result["backup_error"] = str(exc)

                if backup_ok:
                    result["backup"] = str(tar_file.relative_to(repo_path).as_posix())
                else:
                    # Backup failed: delete NOTHING, preserve all leftovers
                    result["preserved"] = list(leftovers)
                    return result

            for rel in leftovers:
                p = repo_path / rel
                is_litter = self._is_stale_tool_litter(rel)
                is_removable = self._is_removable_leftover(rel)
                if not (is_removable or is_litter):
                    result["preserved"].append(rel)
                    continue
                if is_removable:
                    try:
                        proc = _run_git(repo_path, ["rm", "-f", "--", rel])
                        if proc.returncode == 0:
                            # Cleanly removed via git (staged deletion of a tracked orphan).
                            result["removed"].append(rel)
                        elif p.exists() or p.is_symlink():
                            # git rm failed but the path is still present: force-unlink it, and record
                            # it as a DEGRADED removal, NOT a clean `removed` (IPD awretrofit Order 04,
                            # L01/E-05) - the filesystem and the git index may now disagree, which a
                            # caller/report must be able to see rather than trusting a clean-removed
                            # label.
                            p.unlink()
                            result.setdefault("degraded", []).append(rel)
                        else:
                            # git rm nonzero but the path is already gone: treat as removed.
                            result["removed"].append(rel)
                    except OSError:
                        result["preserved"].append(rel)
                elif is_litter:
                    try:
                        if p.is_file() or p.is_symlink():
                            p.unlink()
                            result["removed"].append(rel)
                        elif p.is_dir():
                            p.rmdir()
                            result["removed"].append(rel)
                    except OSError:
                        result["preserved"].append(rel)
        else:
            # keep/defer: nothing is deleted; every leftover is preserved.
            result["preserved"] = list(leftovers)

        # Prune now-empty legacy directories (never a directory that still holds content -
        # a directory retaining preserved files is not empty, so it is left intact).
        for root_name in self._LEGACY_LEFTOVER_ROOTS:
            root = repo_path / root_name
            if not root.is_dir():
                continue
            for d in sorted(
                (p for p in root.rglob("*") if p.is_dir()),
                key=lambda x: len(x.parts),
                reverse=True,
            ):
                try:
                    rel_d = str(d.relative_to(repo_path).as_posix())
                    # Under keep/defer, preserve directory skeletons that were classified as stale litter
                    if leftover_disposition != "remove" and rel_d in stale_tool_litter:
                        continue
                    if not any(d.iterdir()):
                        d.rmdir()
                except OSError:
                    pass
            try:
                rel_root = str(root.relative_to(repo_path).as_posix())
                if (
                    (
                        leftover_disposition == "remove"
                        or rel_root not in stale_tool_litter
                    )
                    and root.is_dir()
                    and not any(root.iterdir())
                ):
                    root.rmdir()
            except OSError:
                pass

        return result

    def _acquire_lock(self, transaction_id: str) -> None:
        """Acquire writer lock or throw TransactionLockError."""
        self.lock_file.parent.mkdir(parents=True, exist_ok=True)
        if self.lock_file.exists():
            try:
                data = json.loads(self.lock_file.read_text(encoding="utf-8"))
                pid = data.get("pid")
                # Check if pid is alive
                if pid and pid != os.getpid():
                    from agent_workflows import platform_lock

                    if platform_lock.pid_alive(pid) is True:
                        # Process exists, lock is held by another process
                        raise TransactionLockError(
                            f"Migration writer lock held by active PID {pid} (tx: {data.get('transaction_id')})"
                        )
            except (json.JSONDecodeError, TransactionLockError):
                if self.lock_file.exists():
                    raise

        lock_data = {
            "transaction_id": transaction_id,
            "pid": os.getpid(),
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }
        tmp_lock = self.lock_file.parent / f".tmp_lock_{os.getpid()}"
        with open(tmp_lock, "w", encoding="utf-8") as f:
            json.dump(lock_data, f, indent=2)
        os.replace(tmp_lock, self.lock_file)

    def _release_lock(self) -> None:
        """Release writer lock."""
        if self.lock_file.exists():
            try:
                data = json.loads(self.lock_file.read_text(encoding="utf-8"))
                if data.get("pid") == os.getpid():
                    self.lock_file.unlink(missing_ok=True)
            except Exception:
                self.lock_file.unlink(missing_ok=True)

    def _save_transaction(self, tx_data: Dict[str, Any]) -> None:
        """Save transaction journal atomically."""
        self.transaction_file.parent.mkdir(parents=True, exist_ok=True)
        tx_data["timestamps"]["updated_at"] = time.strftime(
            "%Y-%m-%dT%H:%M:%SZ", time.gmtime()
        )
        tmp_tx = self.transaction_file.parent / f".tmp_tx_{os.getpid()}.json"
        with open(tmp_tx, "w", encoding="utf-8") as f:
            json.dump(tx_data, f, indent=2, sort_keys=True)
        os.replace(tmp_tx, self.transaction_file)

    def _load_transaction(self) -> Optional[Dict[str, Any]]:
        """Load transaction journal if present."""
        if not self.transaction_file.exists():
            return None
        try:
            return json.loads(self.transaction_file.read_text(encoding="utf-8"))
        except Exception:
            return None

    def execute_migration(
        self,
        target_backend: str = "repository",
        dry_run: bool = False,
        fault_injection: Optional[str] = None,
        plan_doc: Optional[Dict[str, Any]] = None,
        resume_tx: Optional[Dict[str, Any]] = None,
        leftover_disposition: str = "defer",
        rename_to_grammar: bool = False,
        backfill_ids: bool = True,
    ) -> MigrationPlan:
        """Execute transactional move-verify-switch migration.

        When ``resume_tx`` is provided (a persisted, interrupted transaction), REUSE its
        items, move_journal, and transaction_id rather than rebuilding a fresh inventory:
        after a partial MOVE the legacy sources are gone, so a fresh inventory would no
        longer see them and the partial move could neither complete nor reverse (IPD 56feg-jit32
        E-06). The move phase is idempotent on re-entry (already-journaled items are skipped).
        """
        repo_path = Path(self.target_repo)

        # 1. Build or validate input plan/inventory/map
        if resume_tx is None and plan_doc is None:
            roots = inv_mod._default_roots(repo_path)
            inv_res = inv_mod.inventory(repo_path, roots, False)
            map_res = inv_mod.build_migration_map(repo_path, inv_res, target_backend)
            risk_res = inv_mod.analyze_migration_risks(repo_path, inv_res, map_res)
            plan_doc = {
                "schema_version": inv_mod.SCHEMA_VERSION,
                "inventory": inv_res,
                "migration_map": map_res,
                "risk_analysis": risk_res,
                "valid": inv_res.get("valid", False)
                and map_res.get("valid", False)
                and risk_res.get("valid", False),
            }

        if resume_tx is None:
            assert plan_doc is not None
            if not plan_doc.get("valid", False):
                errors = plan_doc.get("risk_analysis", {}).get("errors") or []
                raise PreflightGateError(
                    f"Migration plan invalid: {errors}"
                    + _unknown_owner_hint(plan_doc.get("inventory", {}), errors)
                )

        if dry_run:
            return self.plan_migration(target_backend)

        # Fault injection: stale-input / concurrent-writer
        if fault_injection == "stale-input":
            raise StaleInputError(
                "Fault injected: stale input inventory digest mismatch"
            )
        if fault_injection == "concurrent-writer":
            # Simulate lock held by external process
            self._acquire_lock("ext-tx-999")
            # Overwrite lock pid to fictitious active PID
            lock_data = {
                "transaction_id": "ext-tx-999",
                "pid": 99999,
                "timestamp": "2026-08-10T00:00:00Z",
            }
            with open(self.lock_file, "w", encoding="utf-8") as f:
                json.dump(lock_data, f)
            raise TransactionLockError("Migration writer lock held by active PID 99999")

        # Create unique transaction state machine (E-01), or REUSE the interrupted one on resume.
        if resume_tx is not None:
            tx_id = resume_tx["transaction_id"]
            tx_data = resume_tx
        else:
            assert plan_doc is not None
            tx_id = f"tx-{int(time.time())}-{os.getpid()}"
            inv_json = json.dumps(plan_doc["inventory"], sort_keys=True)
            map_json = json.dumps(plan_doc["migration_map"], sort_keys=True)
            inv_digest = _sha256_str(inv_json)
            map_digest = _sha256_str(map_json)
            policy_digest = _sha256_str(target_backend)

            git_head = _run_git(repo_path, ["rev-parse", "HEAD"]).stdout.strip()

            tx_data = {
                "transaction_id": tx_id,
                "schema_version": self.SCHEMA_VERSION,
                "status": "initialized",
                "target_backend": target_backend,
                "inventory_digest": inv_digest,
                "map_digest": map_digest,
                "policy_digest": policy_digest,
                "source_git_identity": git_head,
                "target_git_identity": git_head,
                "last_verified_checkpoint": "initialized",
                "timestamps": {
                    "started_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                    "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                },
                "acknowledgements": {"user_confirmed": True},
                "phase_journal": [
                    {
                        "phase": "initialized",
                        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                    }
                ],
                "plan_summary": {
                    "total_items": plan_doc["risk_analysis"]["item_counts"]["total"],
                    "total_bytes": plan_doc["risk_analysis"]["total_bytes"],
                },
                "items": plan_doc["migration_map"].get("items", []),
                # Persist the inventory items so a RESUME can rebuild inv_item_map without a
                # fresh inventory (which would miss already-moved sources) - IPD 56feg-jit32 E-06.
                "inventory_items": plan_doc.get("inventory", {}).get("items", []),
            }

        # Acquire lock (E-02)
        self._acquire_lock(tx_id)
        tx_data["status"] = "locked"
        tx_data["last_verified_checkpoint"] = "locked"
        tx_data["phase_journal"].append(
            {
                "phase": "locked",
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            }
        )
        self._save_transaction(tx_data)

        # Build lookup map from inventory items (persisted in the transaction so RESUME does
        # not need a fresh inventory that would miss already-moved sources - IPD 56feg-jit32 E-06).
        inv_item_map = {
            item["item_id"]: item for item in tx_data.get("inventory_items", [])
        }

        # Preflight revalidation (E-02)
        # Check git dirty/unmerged
        proc_unmerged = _run_git(repo_path, ["ls-files", "-u"])
        if proc_unmerged.stdout.strip():
            self._release_lock()
            raise PreflightGateError(
                f"Git repository has unmerged files: {proc_unmerged.stdout.strip()}"
            )

        # Re-verify source file hashes before copy
        for mapping in tx_data["items"]:
            item_id = mapping.get("item_id")
            inv_item = inv_item_map.get(item_id, {})
            src_rel = (
                inv_item.get("repo_relpath")
                or f"{mapping.get('source_root', '')}/{mapping.get('source_relpath', '')}".strip(
                    "/"
                )
            )
            src_p = repo_path / src_rel
            if src_p.is_file() and not src_p.is_symlink():
                cur_hash = _sha256_file(src_p)
                exp_hash = inv_item.get("sha256")
                if exp_hash and cur_hash != exp_hash:
                    self._release_lock()
                    raise PreflightGateError(
                        f"Source file changed since inventory: {src_rel}"
                    )

        if fault_injection == "disk-loss":
            self._release_lock()
            raise PreflightGateError("Fault injected: disk space lost during preflight")
        if fault_injection == "permission-loss":
            self._release_lock()
            raise PreflightGateError("Fault injected: permission lost during preflight")

        # Copy phase (E-03)
        if fault_injection == "copy-failure":
            tx_data["status"] = "failed"
            self._save_transaction(tx_data)
            self._release_lock()
            raise MigrationError("Fault injected: copy failed during staging")

        # MOVE phase (IPD 56feg-jit32): relocate each classified item to its resolved
        # destination as a MOVE (no retained legacy twin), journaling each relocation
        # PER ITEM before the next so a crash leaves a precise, resumable record. A prior
        # run's move_journal is reused on re-entry (resume) so already-moved items are
        # skipped rather than re-processed against a source that is now gone.
        move_journal: List[Dict[str, Any]] = tx_data.get("move_journal", [])
        journaled_ids = {e["item_id"] for e in move_journal}
        copied_records = tx_data.get("copied_records", [])
        # Destinations already occupied by THIS transaction's moves (for dedup-remove).
        dest_seen = {
            e["destination"] for e in move_journal if e.get("action") == "move"
        }

        for mapping in tx_data["items"]:
            item_id = mapping.get("item_id")
            if item_id in journaled_ids:
                continue  # already relocated in a prior (interrupted) run; resume-safe
            inv_item = inv_item_map.get(item_id, {})
            src_rel = (
                inv_item.get("repo_relpath")
                or f"{mapping.get('source_root', '')}/{mapping.get('source_relpath', '')}".strip(
                    "/"
                )
            )
            src_p = repo_path / src_rel
            dst_p = self._resolve_destination_path(
                mapping["destination_relpath"], target_backend
            )
            # Optional rename-on-migrate (backlog 20vuh-vod92 / awnaming OQ-02): append the class-correct
            # .type.md facet to the destination name BEFORE the dedup dest_seen check and journaling,
            # so twins dedup on the final name and rollback (which reverses via the journaled
            # destination) restores correctly. comms/research/non-durable names are left bare.
            if rename_to_grammar:
                facet = _grammar_facet_for(
                    mapping["destination_relpath"],
                    mapping.get("destination_root_class", ""),
                )
                dst_p = _apply_grammar_facet(dst_p, facet)
            disposition = mapping.get("disposition", "migrate")
            was_tracked = inv_item.get("git_state") == "tracked"
            exp_hash = inv_item.get("sha256")

            # Host-required discovery files (host-adapter-in-place) are preserved at their exact
            # repo-root path per spec S3.1/S9; they are NEVER moved (doing so would defeat host
            # discovery and, for a root item, operate on the .aw directory). Leave them untouched.
            if mapping.get("destination_root_class") == "host-adapter-in-place":
                continue

            if disposition not in ("migrate", "preserve") or not (
                src_p.exists() or src_p.is_symlink()
            ):
                continue

            # Only FILES and SYMLINKS are relocated; directory inventory entries are not moved
            # as units (their contained files carry the move, and destination parents are created
            # on demand). This mirrors the pre-move behavior (which guarded on `is_file`).
            if src_p.is_dir() and not src_p.is_symlink():
                continue

            # Dedup twin: build_migration_map may map two identical-hash sources to ONE
            # destination. The first is MOVED; a later identical source cannot be moved onto
            # the already-moved destination, so it is REMOVED (recorded for reversal).
            if str(dst_p) in dest_seen:
                if was_tracked:
                    _run_git(Path(self.target_repo), ["rm", "-f", "--", str(src_p)])
                    if src_p.exists() or src_p.is_symlink():
                        src_p.unlink()
                else:
                    src_p.unlink()
                entry = {
                    "item_id": item_id,
                    "source": str(src_p),
                    "destination": str(dst_p),
                    "hash": exp_hash,
                    "was_tracked": was_tracked,
                    "action": "dedup-remove",
                }
                move_journal.append(entry)
                journaled_ids.add(item_id)
                tx_data["move_journal"] = move_journal
                self._save_transaction(tx_data)
                continue

            untrack_dest = mapping.get("destination_root_class") == "workflow-artifacts"
            if untrack_dest:
                self._perform_move_untracked(src_p, dst_p, was_tracked)
            else:
                self._perform_move(src_p, dst_p, was_tracked)

            # Verify the DESTINATION (the source is gone after the move).
            if not dst_p.is_symlink():
                staged_hash = _sha256_file(dst_p)
                if exp_hash and staged_hash != exp_hash:
                    tx_data["status"] = "failed"
                    self._save_transaction(tx_data)
                    self._release_lock()
                    raise VerificationError(f"Moved-file hash mismatch for {dst_p}")
            else:
                staged_hash = exp_hash

            move_entry: Dict[str, Any] = {
                "item_id": item_id,
                "source": str(src_p),
                "destination": str(dst_p),
                "hash": staged_hash,
                "was_tracked": was_tracked,
                "action": "move",
            }
            if untrack_dest:
                move_entry["destination_untracked"] = True
            move_journal.append(move_entry)
            journaled_ids.add(item_id)
            dest_seen.add(str(dst_p))
            copied_records.append(
                {
                    "source": str(src_p),
                    "destination": str(dst_p),
                    "hash": staged_hash,
                }
            )
            # Persist the journal PER ITEM (crash-safe resume, E-06).
            tx_data["move_journal"] = move_journal
            tx_data["copied_records"] = copied_records
            self._save_transaction(tx_data)

        if fault_injection == "verify-mismatch":
            tx_data["status"] = "failed"
            self._save_transaction(tx_data)
            self._release_lock()
            raise VerificationError(
                "Fault injected: verification hash mismatch after staging"
            )

        tx_data["status"] = "staged"
        tx_data["last_verified_checkpoint"] = "staged"
        tx_data["phase_journal"].append(
            {
                "phase": "staged",
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            }
        )
        self._save_transaction(tx_data)

        # Verification phase (E-03)
        tx_data["status"] = "verified"
        tx_data["last_verified_checkpoint"] = "verified"
        tx_data["phase_journal"].append(
            {
                "phase": "verified",
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            }
        )
        self._save_transaction(tx_data)

        # Switch phase (E-04) - Written LAST
        if fault_injection == "switch-failure":
            tx_data["status"] = "failed"
            self._save_transaction(tx_data)
            self._release_lock()
            raise SwitchError("Fault injected: policy switch failed")

        config_file = self.config_dir / "config.json"
        self.config_dir.mkdir(parents=True, exist_ok=True)
        if config_file.exists():
            cfg_data = json.loads(config_file.read_text(encoding="utf-8"))
        else:
            cfg_data = {}
        cfg_data["records_backend"] = target_backend

        tmp_cfg = self.config_dir / f".tmp_config_{os.getpid()}.json"
        with open(tmp_cfg, "w", encoding="utf-8") as f:
            json.dump(cfg_data, f, indent=2)
        os.replace(tmp_cfg, config_file)

        # Durable switch receipt
        self.switch_receipt_file.parent.mkdir(parents=True, exist_ok=True)
        receipt_data = {
            "transaction_id": tx_id,
            "target_backend": target_backend,
            "switched_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "policy_file": str(config_file),
            "policy_digest": tx_data.get("policy_digest"),
            "authority": "switched",
        }
        with open(self.switch_receipt_file, "w", encoding="utf-8") as f:
            json.dump(receipt_data, f, indent=2)

        if fault_injection == "kill-after-switch-before-receipt":
            # Simulate process kill after policy switch but before full transaction completion
            tx_data["status"] = "switched"
            tx_data["last_verified_checkpoint"] = "switched"
            self._save_transaction(tx_data)
            self._release_lock()
            raise MigrationError(
                "Fault injected: process killed after policy switch write"
            )

        tx_data["status"] = "switched"
        tx_data["last_verified_checkpoint"] = "switched"
        tx_data["phase_journal"].append(
            {
                "phase": "switched",
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            }
        )
        self._save_transaction(tx_data)

        # Move-journal manifest (IPD 56feg-jit32 E-05): under move-not-copy there is no retained
        # legacy twin; the manifest records the MOVES performed (the authoritative rollback
        # source) plus the leftover disposition. `mappings` is kept (the moves) for the legacy
        # `cleanup` consumer, but its meaning is now "what was moved", not "copies to delete".
        self.retention_manifest_file.parent.mkdir(parents=True, exist_ok=True)
        retention_data = {
            "transaction_id": tx_id,
            "retained_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "mappings": copied_records,
            "move_journal": tx_data.get("move_journal", []),
            "rollback_instructions": "Execute `aw migrate-layout rollback` to reverse the moves and restore policy.",
            "retention_trigger": "post-migration independent postcheck",
            "cleanup_allowed": False,
        }
        with open(self.retention_manifest_file, "w", encoding="utf-8") as f:
            json.dump(retention_data, f, indent=2)

        # Relocate gitignored legacy `.agents/{prompts,comms}/untracked/` lanes into the
        # canonical records root without clobbering, and prune emptied legacy directories
        # before leftover handling inspects `.agents/`.
        untracked_relocations = self._relocate_legacy_untracked_lanes(target_backend)
        tx_data.setdefault("untracked_lane_relocations", []).extend(
            untracked_relocations
        )
        self._save_transaction(tx_data)

        # Interactive leftover disposition (IPD 56feg-jit32 E-04): after the moves, anything still
        # under the legacy roots is UNMOVED/unclassified material. Decide its fate - keep (leave
        # in place), remove (delete), or defer (record for a later cleanup). Non-interactive
        # default is `defer` (never deletes without an explicit choice). Only truly-empty legacy
        # directories are pruned; a directory that still holds content is never removed.
        leftover_result = self._handle_leftovers(
            tx_data, leftover_disposition=leftover_disposition
        )
        tx_data["leftover_disposition"] = leftover_result
        self._save_transaction(tx_data)

        # USABILITY PASS. Moving the files is not enough for them to WORK: measured in a real
        # downstream repo, every migrated plan lacked the `- Id:` handle that `aw ipd begin`,
        # `aw ipd finalize` and `aw ipd set executed` all require, and the repo had no
        # `.aw/.gitignore`, so the per-machine `.aw/state/` receipts (which embed absolute home
        # paths) showed up as committable. Both are fixed here and journaled for rollback.
        if backfill_ids:
            tx_data["id_backfill"] = self._backfill_plan_ids(tx_data)
        tx_data["gitignore_written"] = self._ensure_gitignore(target_backend)
        tx_data["cutovers_stamped"] = self._stamp_cutovers()
        self._save_transaction(tx_data)

        tx_data["status"] = "retained"
        tx_data["last_verified_checkpoint"] = "retained"
        tx_data["phase_journal"].append(
            {
                "phase": "retained",
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            }
        )
        self._save_transaction(tx_data)

        # Git boundary staging plan generation (E-06)
        git_plans = self.generate_git_staging_plans(tx_data["items"])
        tx_data["git_staging_plans"] = git_plans

        if fault_injection == "cross-git-partial-stage":
            tx_data["status"] = "failed"
            self._save_transaction(tx_data)
            self._release_lock()
            raise MigrationError("Fault injected: cross-git partial staging failure")

        tx_data["status"] = "completed"
        tx_data["last_verified_checkpoint"] = "completed"
        tx_data["timestamps"]["completed_at"] = time.strftime(
            "%Y-%m-%dT%H:%M:%SZ", time.gmtime()
        )
        tx_data["phase_journal"].append(
            {
                "phase": "completed",
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            }
        )
        self._save_transaction(tx_data)

        self._release_lock()
        return self.plan_migration(target_backend)

    def status_migration(self) -> Dict[str, Any]:
        """Return migration transaction status."""
        tx = self._load_transaction()
        if not tx:
            return {
                "active": False,
                "status": "none",
                "authority": "legacy",
                "lock_held": self.lock_file.exists(),
            }

        has_receipt = self.switch_receipt_file.exists()
        authority = (
            "switched"
            if has_receipt or tx.get("status") in ("switched", "retained", "completed")
            else "legacy"
        )
        return {
            "active": tx.get("status") not in ("completed", "rolled_back"),
            "transaction_id": tx.get("transaction_id"),
            "status": tx.get("status"),
            "last_verified_checkpoint": tx.get("last_verified_checkpoint"),
            "authority": authority,
            "target_backend": tx.get("target_backend"),
            "lock_held": self.lock_file.exists(),
            "switch_receipt": has_receipt,
            "retention_manifest": self.retention_manifest_file.exists(),
        }

    def resume_migration(self, fault_injection: Optional[str] = None) -> Dict[str, Any]:
        """Idempotently resume interrupted migration from last checkpoint (E-07)."""
        tx = self._load_transaction()
        if not tx:
            raise MigrationError("No migration transaction found to resume.")

        if tx.get("status") == "completed":
            return {"status": "completed", "message": "Transaction already completed."}

        # Re-acquire lock
        self._acquire_lock(tx["transaction_id"])
        checkpoint = tx.get("last_verified_checkpoint", "initialized")

        if checkpoint in ("initialized", "locked"):
            # Re-drive the SAME transaction (reusing its items + move_journal), never a fresh
            # inventory: after a partial MOVE the legacy sources are gone (IPD 56feg-jit32 E-06).
            # Release the lock we just took so execute_migration can re-acquire it cleanly.
            self._release_lock()
            self.execute_migration(
                target_backend=tx.get("target_backend", "repository"),
                fault_injection=fault_injection,
                resume_tx=tx,
            )
            return {"status": "completed", "resumed_from": checkpoint}

        if checkpoint in ("staged", "verified"):
            # Complete switch, retention, completed
            target_backend = tx.get("target_backend", "repository")
            config_file = self.config_dir / "config.json"
            self.config_dir.mkdir(parents=True, exist_ok=True)
            cfg_data = (
                json.loads(config_file.read_text(encoding="utf-8"))
                if config_file.exists()
                else {}
            )
            cfg_data["records_backend"] = target_backend
            tmp_cfg = self.config_dir / f".tmp_config_{os.getpid()}.json"
            with open(tmp_cfg, "w", encoding="utf-8") as f:
                json.dump(cfg_data, f, indent=2)
            os.replace(tmp_cfg, config_file)

            receipt_data = {
                "transaction_id": tx["transaction_id"],
                "target_backend": target_backend,
                "switched_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "authority": "switched",
            }
            with open(self.switch_receipt_file, "w", encoding="utf-8") as f:
                json.dump(receipt_data, f, indent=2)

            tx["status"] = "completed"
            tx["last_verified_checkpoint"] = "completed"
            self._save_transaction(tx)
            self._release_lock()
            return {"status": "completed", "resumed_from": checkpoint}

        if checkpoint in ("switched", "retained"):
            tx["status"] = "completed"
            tx["last_verified_checkpoint"] = "completed"
            self._save_transaction(tx)
            self._release_lock()
            return {"status": "completed", "resumed_from": checkpoint}

        self._release_lock()
        return {"status": tx.get("status"), "resumed_from": checkpoint}

    def rollback_migration(
        self, fault_injection: Optional[str] = None
    ) -> Dict[str, Any]:
        """Roll back migration transaction cleanly (E-07)."""
        tx = self._load_transaction()

        # If policy switch occurred, revert policy back to legacy
        config_file = self.config_dir / "config.json"
        if config_file.exists():
            cfg_data = json.loads(config_file.read_text(encoding="utf-8"))
            cfg_data["records_backend"] = "legacy"
            # Atomic write (IPD awretrofit Order 04, L01/E-05): temp-file + os.replace, matching the
            # forward-switch idiom - a crash mid-rollback cannot truncate/corrupt config.json.
            tmp_cfg = config_file.parent / f".tmp_config_{os.getpid()}.json"
            with open(tmp_cfg, "w", encoding="utf-8") as f:
                json.dump(cfg_data, f, indent=2)
            os.replace(tmp_cfg, config_file)

        # Remove switch receipt & retention manifest
        if self.switch_receipt_file.exists():
            self.switch_receipt_file.unlink()
        if self.retention_manifest_file.exists():
            self.retention_manifest_file.unlink()

        # Reverse the MOVE journal (IPD 56feg-jit32): the apply MOVED classified items (no
        # retained twin), so rollback must MOVE them back, not merely delete a staged copy.
        # Iterate in REVERSE so a dedup twin is restored FROM the surviving destination BEFORE
        # that destination is itself moved back. This is safe from a PARTIAL (mid-move,
        # resumed-or-not) state because it only reverses what the journal actually recorded.
        # Undo the usability pass FIRST, while the files are still at their migrated paths: strip
        # exactly the `- Id:` lines this transaction inserted (restoring the original bytes), and
        # remove a `.aw/.gitignore` it created from nothing.
        for entry in (tx or {}).get("id_backfill", []) or []:
            p = Path(entry["path"])
            try:
                text = p.read_text(encoding="utf-8")
            except OSError:
                continue
            line = f"- Id: {entry['id6']}\n"
            if line in text:
                p.write_text(text.replace(line, "", 1), encoding="utf-8")
        stamped = (tx or {}).get("cutovers_stamped") or {}
        if stamped.get("created"):
            try:
                Path(stamped["path"]).unlink()
            except OSError:
                pass
        target_top = Path(self.target_repo).resolve()
        gi = (tx or {}).get("gitignore_written") or {}
        if gi.get("created"):
            if self._git_toplevel(target_top) is not None:
                _run_git(
                    target_top,
                    ["rm", "--cached", "--ignore-unmatch", "--", str(gi["path"])],
                )
            try:
                Path(gi["path"]).unlink()
            except OSError:
                pass

        move_journal = (tx or {}).get("move_journal", [])
        for entry in reversed(move_journal):
            src_p = Path(entry["source"])
            dst_p = Path(entry["destination"])
            was_tracked = entry.get("was_tracked", False)
            action = entry.get("action", "move")
            if action == "dedup-remove":
                # The twin's source was removed in favor of the surviving destination;
                # restore it by copying the destination bytes back to the source path.
                if dst_p.exists() and not src_p.exists():
                    src_p.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(dst_p, src_p)
                    if was_tracked:
                        self._restore_tracked_source(target_top, src_p)
                continue
            # action == "move": relocate the destination back to the original source.
            if dst_p.exists() or dst_p.is_symlink():
                if entry.get("destination_untracked"):
                    src_p.parent.mkdir(parents=True, exist_ok=True)
                    self._raw_move(dst_p, src_p)
                    if was_tracked:
                        self._restore_tracked_source(target_top, src_p)
                else:
                    self._perform_move(dst_p, src_p, was_tracked)

        self._rollback_untracked_lane_relocations(
            (tx or {}).get("untracked_lane_relocations") or [],
            (tx or {}).get("target_backend", "repository"),
            prune_above_untracked=True,
        )

        # Prune any now-empty relocated-class directories left under .aw/ (never touch
        # host-adapter-in-place destinations, whose "destination" is a live repo-root path).
        if tx and "items" in tx:
            rb_backend = (tx or {}).get("target_backend", "repository")
            for mapping in tx["items"]:
                if mapping.get("destination_root_class") == "host-adapter-in-place":
                    continue
                dst_p = self._resolve_destination_path(
                    mapping["destination_relpath"], rb_backend
                )
                parent = dst_p.parent
                try:
                    while (
                        parent != parent.parent
                        and self._is_within(parent, self.aw_dir)
                        and parent.is_dir()
                        and not any(parent.iterdir())
                    ):
                        parent.rmdir()
                        parent = parent.parent
                except OSError:
                    pass

        if tx:
            tx["status"] = "rolled_back"
            tx["last_verified_checkpoint"] = "rolled_back"
            self._save_transaction(tx)

        self._release_lock()
        return {"status": "rolled_back", "authority": "legacy"}

    # ------------------------------------------------------------------
    # Embedded stage-one helpers for chained metadata migration (m0001)
    # ------------------------------------------------------------------

    def _select_embedded_target_backend(self) -> str:
        """Select target backend: preserve configured companion/home, default unconfigured to repository."""
        prov = self.ctx.provenance.get("records_backend")
        prov_source = (
            prov.get("source")
            if isinstance(prov, dict)
            else getattr(prov, "source", None)
        )
        if (
            prov_source is not None
            and prov_source != PrecedenceLevel.BUILTIN_DEFAULTS.value
            and self.ctx.records_backend
            in ("repository", "repository-untracked", "companion", "home")
        ):
            return str(self.ctx.records_backend)
        return "repository"

    def _short_group_label(self, path: Path) -> str:
        """Return a short root-group label like `.agents/plans` or `.aw/records/plans`."""
        repo = Path(self.target_repo).resolve()
        try:
            rel = path.resolve().relative_to(repo).as_posix()
        except (ValueError, OSError):
            records_root = self._records_root_for_backend(
                self._select_embedded_target_backend()
            )
            try:
                sub = path.resolve().relative_to(records_root.resolve()).as_posix()
                first = sub.split("/", 1)[0] if sub else ""
                return f"<records>/{first}" if first else "<records>"
            except (ValueError, OSError):
                return str(path)
        parts = rel.split("/")
        depth = 3 if parts[:2] in ([".aw", "records"], [".agents", "docs"]) else 2
        return "/".join(parts[:depth])

    def _summarize_planned_groups(
        self, plan_doc: Dict[str, Any]
    ) -> Tuple[int, Dict[str, int]]:
        """Compute planned movable item count and root-group mapping counts."""
        repo_path = Path(self.target_repo)
        target_backend = str(plan_doc.get("target_backend") or "repository")
        inv_item_map = {
            item["item_id"]: item
            for item in plan_doc.get("inventory", {}).get("items", [])
        }
        groups: Dict[str, int] = {}
        planned_count = 0
        for mapping in plan_doc.get("migration_map", {}).get("items", []):
            if mapping.get("source_root") == "installer-backups":
                continue
            if mapping.get("destination_root_class") == "host-adapter-in-place":
                continue
            if mapping.get("disposition", "migrate") not in ("migrate", "preserve"):
                continue
            inv_item = inv_item_map.get(mapping.get("item_id"), {})
            if inv_item.get("kind") == "directory":
                continue
            src_rel = (
                inv_item.get("repo_relpath")
                or f"{mapping.get('source_root', '')}/{mapping.get('source_relpath', '')}".strip(
                    "/"
                )
            )
            src_p = repo_path / src_rel
            if not (src_p.exists() or src_p.is_symlink()):
                continue
            if src_p.is_dir() and not src_p.is_symlink():
                continue
            dst_p = self._resolve_destination_path(
                mapping["destination_relpath"], target_backend
            )
            key = (
                f"{self._short_group_label(src_p)} -> {self._short_group_label(dst_p)}"
            )
            groups[key] = groups.get(key, 0) + 1
            planned_count += 1
        return planned_count, dict(
            sorted(groups.items(), key=lambda kv: (-kv[1], kv[0]))
        )

    def plan_embedded_stage_one(
        self, target_backend: Optional[str] = None
    ) -> Dict[str, Any]:
        """Build a stage-one layout plan from legacy roots via ``layout_inventory``."""
        repo_path = Path(self.target_repo)
        eff_backend = (
            target_backend
            if target_backend is not None
            else self._select_embedded_target_backend()
        )
        roots = [
            (label, root_path)
            for label, root_path in inv_mod._default_roots(repo_path)
            if label != "installer-backups"
        ]
        inv_res = inv_mod.inventory(repo_path, roots, False)
        map_res = inv_mod.build_migration_map(repo_path, inv_res, eff_backend)
        risk_res = inv_mod.analyze_migration_risks(repo_path, inv_res, map_res)
        plan_doc: Dict[str, Any] = {
            "schema_version": inv_mod.SCHEMA_VERSION,
            "target_backend": eff_backend,
            "inventory": inv_res,
            "migration_map": map_res,
            "risk_analysis": risk_res,
            "valid": bool(inv_res.get("valid", False))
            and bool(map_res.get("valid", False))
            and bool(risk_res.get("valid", False)),
        }
        planned_count, groups = self._summarize_planned_groups(plan_doc)
        plan_doc["planned_count"] = planned_count
        plan_doc["groups"] = groups
        return plan_doc

    @staticmethod
    def _validate_stage_one_plan(plan_doc: Dict[str, Any]) -> None:
        """Raise ``PreflightGateError`` when ``plan_doc`` is invalid."""
        if not plan_doc.get("valid", False):
            errors = plan_doc.get("risk_analysis", {}).get("errors") or []
            raise PreflightGateError(
                f"Migration plan invalid: {errors}"
                + _unknown_owner_hint(plan_doc.get("inventory", {}), errors)
            )

    def project_stage_one_to_scratch(
        self,
        plan_doc: Dict[str, Any],
        scratch_root: Union[str, Path],
        *,
        backfill_ids: bool = False,
    ) -> Dict[str, Any]:
        """Project planned stage-one items into ``scratch_root`` without touching the live checkout."""
        self._validate_stage_one_plan(plan_doc)
        if backfill_ids:
            raise MigrationError(
                "Embedded stage-one scratch projection requires backfill_ids=False"
            )

        repo_path = Path(self.target_repo)
        scratch_path = Path(scratch_root)
        target_backend = str(plan_doc.get("target_backend") or "repository")
        inv_item_map = {
            item["item_id"]: item
            for item in plan_doc.get("inventory", {}).get("items", [])
        }

        projected_count = 0
        dedup_skipped = 0
        dest_seen: Dict[Path, Optional[str]] = {}

        for mapping in plan_doc.get("migration_map", {}).get("items", []):
            if mapping.get("source_root") == "installer-backups":
                continue
            if mapping.get("destination_root_class") == "host-adapter-in-place":
                continue
            if mapping.get("disposition", "migrate") not in ("migrate", "preserve"):
                continue
            inv_item = inv_item_map.get(mapping.get("item_id"), {})
            if inv_item.get("kind") == "directory":
                continue

            src_rel = (
                inv_item.get("repo_relpath")
                or f"{mapping.get('source_root', '')}/{mapping.get('source_relpath', '')}".strip(
                    "/"
                )
            )
            src_p = repo_path / src_rel
            if not (src_p.exists() or src_p.is_symlink()):
                continue
            if src_p.is_dir() and not src_p.is_symlink():
                continue

            dst_rel = str(mapping["destination_relpath"]).lstrip("/")
            # Never let local.json or external records_backend redirect scratch resolution out of scratch_root.
            if (
                target_backend in ("companion", "home")
                and dst_rel == "config/local.json"
            ):
                continue
            if dst_rel == "records" or dst_rel.startswith("records/"):
                sub = dst_rel[len("records") :].lstrip("/")
                dst_p = (
                    scratch_path / ".aw" / "records" / sub
                    if sub
                    else scratch_path / ".aw" / "records"
                )
            else:
                dst_p = scratch_path / ".aw" / dst_rel

            if dst_p in dest_seen or dst_p.exists() or dst_p.is_symlink():
                same_bytes = (
                    dst_p.is_file()
                    and not dst_p.is_symlink()
                    and src_p.is_file()
                    and not src_p.is_symlink()
                    and _sha256_file(dst_p) == _sha256_file(src_p)
                )
                if same_bytes:
                    dedup_skipped += 1
                    continue
                raise MigrationError(
                    f"Scratch projection collision at pre-existing destination: {dst_p}"
                )

            dst_p.parent.mkdir(parents=True, exist_ok=True)
            if src_p.is_symlink():
                os.symlink(os.readlink(src_p), dst_p)
            elif target_backend in ("companion", "home") and dst_rel in (
                "config/config.json",
                "config/project.json",
            ):
                try:
                    cfg_obj = json.loads(src_p.read_text(encoding="utf-8"))
                    if isinstance(cfg_obj, dict) and "records_backend" in cfg_obj:
                        cfg_obj = dict(cfg_obj)
                        cfg_obj["records_backend"] = "repository"
                        dst_p.write_text(
                            json.dumps(cfg_obj, indent=2) + "\n", encoding="utf-8"
                        )
                    else:
                        shutil.copy2(src_p, dst_p)
                except (OSError, ValueError):
                    shutil.copy2(src_p, dst_p)
            else:
                shutil.copy2(src_p, dst_p)

            dest_seen[dst_p] = inv_item.get("sha256")
            projected_count += 1

        return {
            "status": "planned",
            "target_backend": target_backend,
            "planned_count": projected_count,
            "dedup_skipped": dedup_skipped,
            "groups": dict(plan_doc.get("groups") or {}),
        }

    def _snapshot_embedded_configs(self) -> List[Dict[str, Any]]:
        """Capture pre-stage-one existence and exact bytes of config/gitignore files."""
        targets = (
            self.config_dir / "config.json",
            self.config_dir / "project.json",
            self.aw_dir / ".gitignore",
        )
        snaps: List[Dict[str, Any]] = []
        for path in targets:
            existed = path.exists() or path.is_symlink()
            content_b64: Optional[str] = None
            if existed and path.is_file() and not path.is_symlink():
                content_b64 = base64.b64encode(path.read_bytes()).decode("ascii")
            snaps.append(
                {
                    "path": str(path),
                    "existed": existed,
                    "content_b64": content_b64,
                }
            )
        return snaps

    def apply_embedded_stage_one(
        self,
        tx_data: Dict[str, Any],
        plan_doc: Optional[Dict[str, Any]] = None,
        *,
        backfill_ids: bool = False,
        leftover_disposition: str = "defer",
        caller_holds_lock: bool = True,
        resume: bool = False,
    ) -> Dict[str, Any]:
        """Execute (or resume) stage-one layout migration inside ``tx_data['layout_stage']``.

        Never acquires or releases ``self.lock_file`` and never overwrites top-level
        ``tx_data`` keys outside ``tx_data['layout_stage']`` and ``tx_data['timestamps']``.
        """
        if not caller_holds_lock:
            raise TransactionLockError(
                "Embedded stage-one execution requires caller_holds_lock=True"
            )

        repo_path = Path(self.target_repo)
        if not resume:
            if plan_doc is None:
                plan_doc = self.plan_embedded_stage_one()
            self._validate_stage_one_plan(plan_doc)
            target_backend = str(plan_doc.get("target_backend") or "repository")
            ls: Dict[str, Any] = {
                "transaction_id": f"{tx_data.get('transaction_id', 'm0001')}-stage1",
                "status": "initialized",
                "target_backend": target_backend,
                "last_verified_checkpoint": "initialized",
                "items": plan_doc["migration_map"].get("items", []),
                "inventory_items": plan_doc.get("inventory", {}).get("items", []),
                "move_journal": [],
                "copied_records": [],
                "config_snapshots": self._snapshot_embedded_configs(),
                "pre_existing_dirs": {
                    str(d): d.is_dir()
                    for d in (
                        self.records_dir,
                        self.system_dir,
                        self.config_dir,
                        self.workflow_artifacts_dir,
                    )
                },
                "moved_config_pre_switch": None,
                "planned_count": int(plan_doc.get("planned_count") or 0),
                "planned_groups": dict(plan_doc.get("groups") or {}),
            }
            tx_data["layout_stage"] = ls
            self._save_transaction(tx_data)
        else:
            ls = tx_data.get("layout_stage") or {}
            if not ls or not isinstance(ls, dict):
                raise MigrationError(
                    "No embedded layout_stage journal found to resume."
                )
            if ls.get("status") == "completed":
                return ls
            target_backend = str(ls.get("target_backend") or "repository")

        inv_item_map = {item["item_id"]: item for item in ls.get("inventory_items", [])}
        checkpoint = ls.get("last_verified_checkpoint", "initialized")

        if checkpoint in ("initialized", "moving"):
            proc_unmerged = _run_git(repo_path, ["ls-files", "-u"])
            if proc_unmerged.stdout.strip():
                raise PreflightGateError(
                    f"Git repository has unmerged files: {proc_unmerged.stdout.strip()}"
                )

            move_journal: List[Dict[str, Any]] = ls.setdefault("move_journal", [])
            journaled_ids = {e["item_id"] for e in move_journal}
            copied_records: List[Dict[str, Any]] = ls.setdefault("copied_records", [])
            dest_seen = {
                e["destination"] for e in move_journal if e.get("action") == "move"
            }

            if not journaled_ids:
                for mapping in ls.get("items", []):
                    if mapping.get("source_root") == "installer-backups":
                        continue
                    item_id = mapping.get("item_id")
                    inv_item = inv_item_map.get(item_id, {})
                    src_rel = (
                        inv_item.get("repo_relpath")
                        or f"{mapping.get('source_root', '')}/{mapping.get('source_relpath', '')}".strip(
                            "/"
                        )
                    )
                    src_p = repo_path / src_rel
                    if src_p.is_file() and not src_p.is_symlink():
                        cur_hash = _sha256_file(src_p)
                        exp_hash = inv_item.get("sha256")
                        if exp_hash and cur_hash != exp_hash:
                            raise PreflightGateError(
                                f"Source file changed since inventory: {src_rel}"
                            )

            ls["status"] = "moving"
            ls["last_verified_checkpoint"] = "moving"
            self._save_transaction(tx_data)

            target_top = repo_path.resolve()
            for mapping in ls.get("items", []):
                if mapping.get("source_root") == "installer-backups":
                    continue
                item_id = mapping.get("item_id")
                if item_id in journaled_ids:
                    continue
                inv_item = inv_item_map.get(item_id, {})
                src_rel = (
                    inv_item.get("repo_relpath")
                    or f"{mapping.get('source_root', '')}/{mapping.get('source_relpath', '')}".strip(
                        "/"
                    )
                )
                src_p = repo_path / src_rel
                dst_p = self._resolve_destination_path(
                    mapping["destination_relpath"], target_backend
                )
                disposition = mapping.get("disposition", "migrate")
                was_tracked = inv_item.get("git_state") == "tracked"
                exp_hash = inv_item.get("sha256")

                if mapping.get("destination_root_class") == "host-adapter-in-place":
                    continue
                if disposition not in ("migrate", "preserve") or not (
                    src_p.exists() or src_p.is_symlink()
                ):
                    continue
                if src_p.is_dir() and not src_p.is_symlink():
                    continue

                if str(dst_p) in dest_seen:
                    if was_tracked:
                        _run_git(target_top, ["rm", "-f", "--", str(src_p)])
                        if src_p.exists() or src_p.is_symlink():
                            src_p.unlink()
                    else:
                        src_p.unlink()
                    move_journal.append(
                        {
                            "item_id": item_id,
                            "source": str(src_p),
                            "destination": str(dst_p),
                            "hash": exp_hash,
                            "was_tracked": was_tracked,
                            "action": "dedup-remove",
                        }
                    )
                    journaled_ids.add(item_id)
                    self._save_transaction(tx_data)
                    continue

                dst_existed_before = dst_p.exists() or dst_p.is_symlink()
                dst_was_tracked = False
                if dst_existed_before:
                    dst_top = self._git_toplevel(dst_p) or target_top
                    dst_was_tracked = (
                        _run_git(
                            dst_top, ["ls-files", "--error-unmatch", "--", str(dst_p)]
                        ).returncode
                        == 0
                    )

                untrack_dest = (
                    mapping.get("destination_root_class") == "workflow-artifacts"
                )
                if untrack_dest:
                    self._perform_move_untracked(src_p, dst_p, was_tracked)
                else:
                    self._perform_move(src_p, dst_p, was_tracked)

                if not dst_p.is_symlink():
                    staged_hash = _sha256_file(dst_p)
                    if exp_hash and staged_hash != exp_hash:
                        ls["status"] = "failed"
                        self._save_transaction(tx_data)
                        raise VerificationError(f"Moved-file hash mismatch for {dst_p}")
                else:
                    staged_hash = exp_hash

                stage1_entry: Dict[str, Any] = {
                    "item_id": item_id,
                    "source": str(src_p),
                    "destination": str(dst_p),
                    "hash": staged_hash,
                    "was_tracked": was_tracked,
                    "action": "move",
                    "dst_existed_before": dst_existed_before,
                    "dst_was_tracked": dst_was_tracked,
                }
                if untrack_dest:
                    stage1_entry["destination_untracked"] = True
                move_journal.append(stage1_entry)
                journaled_ids.add(item_id)
                dest_seen.add(str(dst_p))
                copied_records.append(
                    {
                        "source": str(src_p),
                        "destination": str(dst_p),
                        "hash": staged_hash,
                    }
                )
                self._save_transaction(tx_data)

            ls["status"] = "staged"
            ls["last_verified_checkpoint"] = "staged"
            self._save_transaction(tx_data)
            checkpoint = "staged"

        config_file = self.config_dir / "config.json"
        if checkpoint in ("staged", "verified"):
            moved_dests = {
                e.get("destination")
                for e in ls.get("move_journal", [])
                if e.get("action") == "move"
            }
            if (
                str(config_file) in moved_dests
                and ls.get("moved_config_pre_switch") is None
                and config_file.is_file()
            ):
                ls["moved_config_pre_switch"] = base64.b64encode(
                    config_file.read_bytes()
                ).decode("ascii")

            self.config_dir.mkdir(parents=True, exist_ok=True)
            if config_file.exists():
                cfg_data = json.loads(config_file.read_text(encoding="utf-8"))
            else:
                cfg_data = {}
            cfg_data["records_backend"] = target_backend
            tmp_cfg = self.config_dir / f".tmp_config_{os.getpid()}.json"
            with open(tmp_cfg, "w", encoding="utf-8") as f:
                json.dump(cfg_data, f, indent=2)
            os.replace(tmp_cfg, config_file)

            self.switch_receipt_file.parent.mkdir(parents=True, exist_ok=True)
            receipt_data = {
                "transaction_id": ls["transaction_id"],
                "target_backend": target_backend,
                "switched_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "policy_file": str(config_file),
                "authority": "switched",
            }
            with open(self.switch_receipt_file, "w", encoding="utf-8") as f:
                json.dump(receipt_data, f, indent=2)

            ls["status"] = "switched"
            ls["last_verified_checkpoint"] = "switched"
            self._save_transaction(tx_data)
            checkpoint = "switched"

        if checkpoint == "switched":
            self.retention_manifest_file.parent.mkdir(parents=True, exist_ok=True)
            retention_data = {
                "transaction_id": ls["transaction_id"],
                "retained_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "mappings": ls.get("copied_records", []),
                "move_journal": ls.get("move_journal", []),
                "rollback_instructions": "Execute `aw migrate-layout rollback` to reverse the moves and restore policy.",
                "retention_trigger": "post-migration independent postcheck",
                "cleanup_allowed": False,
            }
            with open(self.retention_manifest_file, "w", encoding="utf-8") as f:
                json.dump(retention_data, f, indent=2)

            untracked_relocations = self._relocate_legacy_untracked_lanes(
                target_backend
            )
            ls.setdefault("untracked_lane_relocations", []).extend(
                untracked_relocations
            )
            self._save_transaction(tx_data)

            ls["leftover_disposition"] = self._handle_leftovers(
                ls, leftover_disposition=leftover_disposition
            )
            if backfill_ids:
                ls["id_backfill"] = self._backfill_plan_ids(ls)
            else:
                ls["id_backfill"] = []
            ls["gitignore_written"] = self._ensure_gitignore(target_backend)
            ls["cutovers_stamped"] = self._stamp_cutovers()

            summary = self.summarize(ls)
            ls["moved"] = summary["moved"]
            ls["renamed"] = summary["renamed"]
            ls["dedup_removed"] = summary["dedup_removed"]
            ls["groups"] = summary["groups"]

            ls["status"] = "completed"
            ls["last_verified_checkpoint"] = "completed"
            self._save_transaction(tx_data)

        return ls

    def resume_embedded_stage_one(
        self,
        tx_data: Dict[str, Any],
        *,
        backfill_ids: bool = False,
        caller_holds_lock: bool = True,
    ) -> Dict[str, Any]:
        """Resume an interrupted embedded stage-one run from ``tx_data['layout_stage']``."""
        return self.apply_embedded_stage_one(
            tx_data,
            backfill_ids=backfill_ids,
            caller_holds_lock=caller_holds_lock,
            resume=True,
        )

    def rollback_embedded_stage_one(
        self,
        tx_data: Dict[str, Any],
        *,
        caller_holds_lock: bool = True,
    ) -> Dict[str, Any]:
        """Roll back embedded stage one from ``tx_data['layout_stage']`` leaving ``.aw/state`` intact."""
        if not caller_holds_lock:
            raise TransactionLockError(
                "Embedded stage-one rollback requires caller_holds_lock=True"
            )

        ls = tx_data.get("layout_stage")
        if not isinstance(ls, dict):
            return {"status": "none", "reversed_moves": 0}
        if ls.get("status") in (None, "skipped", "planned", "rolled_back"):
            return {"status": ls.get("status") or "none", "reversed_moves": 0}

        config_file = self.config_dir / "config.json"
        moved_dests = {
            e.get("destination")
            for e in ls.get("move_journal", [])
            if e.get("action") == "move"
        }

        # 1. If config.json was moved from legacy .agents/config.json and overwritten by switch,
        # restore its pre-switch bytes before reversing move_journal so the legacy copy is intact.
        if (
            str(config_file) in moved_dests
            and ls.get("moved_config_pre_switch") is not None
        ):
            raw_pre = base64.b64decode(ls["moved_config_pre_switch"].encode("ascii"))
            config_file.parent.mkdir(parents=True, exist_ok=True)
            config_file.write_bytes(raw_pre)

        target_top = Path(self.target_repo).resolve()
        in_git = self._git_toplevel(target_top) is not None
        # 2. Restore pre-stage-one existence and exact bytes of config.json, project.json, .aw/.gitignore.
        for snap in ls.get("config_snapshots") or []:
            snap_path = Path(snap["path"])
            if str(snap_path) == str(config_file) and str(config_file) in moved_dests:
                continue
            if snap.get("existed"):
                b64 = snap.get("content_b64")
                if b64 is not None:
                    snap_path.parent.mkdir(parents=True, exist_ok=True)
                    tmp_p = snap_path.parent / f".tmp_rb_{snap_path.name}_{os.getpid()}"
                    tmp_p.write_bytes(base64.b64decode(b64.encode("ascii")))
                    os.replace(tmp_p, snap_path)
                    if in_git and snap_path == self.aw_dir / ".gitignore":
                        if (
                            _run_git(
                                target_top, ["cat-file", "-e", "HEAD:.aw/.gitignore"]
                            ).returncode
                            == 0
                        ):
                            _run_git(target_top, ["add", "--", str(snap_path)])
                        else:
                            _run_git(
                                target_top,
                                [
                                    "rm",
                                    "--cached",
                                    "--ignore-unmatch",
                                    "--",
                                    str(snap_path),
                                ],
                            )
            else:
                if in_git:
                    _run_git(
                        target_top,
                        ["rm", "--cached", "--ignore-unmatch", "--", str(snap_path)],
                    )
                snap_path.unlink(missing_ok=True)

        # 3. Unlink switch receipt & retention manifest.
        self.switch_receipt_file.unlink(missing_ok=True)
        self.retention_manifest_file.unlink(missing_ok=True)

        # 4. Undo any backfilled IDs if ever enabled.
        for entry in ls.get("id_backfill") or []:
            p = Path(entry["path"])
            try:
                text = p.read_text(encoding="utf-8")
            except OSError:
                continue
            line = f"- Id: {entry['id6']}\n"
            if line in text:
                p.write_text(text.replace(line, "", 1), encoding="utf-8")

        # 5. Reverse move_journal in reverse order.
        target_top = Path(self.target_repo).resolve()
        move_journal = ls.get("move_journal", [])
        for entry in reversed(move_journal):
            src_p = Path(entry["source"])
            dst_p = Path(entry["destination"])
            was_tracked = bool(entry.get("was_tracked", False))
            action = entry.get("action", "move")
            if action == "dedup-remove":
                if (dst_p.exists() or dst_p.is_symlink()) and not (
                    src_p.exists() or src_p.is_symlink()
                ):
                    src_p.parent.mkdir(parents=True, exist_ok=True)
                    if dst_p.is_symlink():
                        os.symlink(os.readlink(dst_p), src_p)
                    else:
                        shutil.copy2(dst_p, src_p)
                    if was_tracked:
                        self._restore_tracked_source(target_top, src_p)
                continue

            if entry.get("dst_existed_before"):
                # Pre-existing identical file at destination: preserve dst_p and copy back to src_p.
                if (dst_p.exists() or dst_p.is_symlink()) and not (
                    src_p.exists() or src_p.is_symlink()
                ):
                    src_p.parent.mkdir(parents=True, exist_ok=True)
                    if dst_p.is_symlink():
                        os.symlink(os.readlink(dst_p), src_p)
                    else:
                        shutil.copy2(dst_p, src_p)
                if was_tracked and (src_p.exists() or src_p.is_symlink()):
                    self._restore_tracked_source(target_top, src_p)
                if entry.get("dst_was_tracked") and (
                    dst_p.exists() or dst_p.is_symlink()
                ):
                    dst_top = self._git_toplevel(dst_p) or target_top
                    _run_git(dst_top, ["add", "--", str(dst_p)])
                continue

            if dst_p.exists() or dst_p.is_symlink():
                if entry.get("destination_untracked"):
                    src_p.parent.mkdir(parents=True, exist_ok=True)
                    self._raw_move(dst_p, src_p)
                    if was_tracked:
                        self._restore_tracked_source(target_top, src_p)
                else:
                    self._perform_move(dst_p, src_p, was_tracked)

        self._rollback_untracked_lane_relocations(
            ls.get("untracked_lane_relocations") or [],
            str(ls.get("target_backend") or "repository"),
            prune_above_untracked=False,
        )

        # 6. Prune newly created empty directories under .aw/records, .aw/system, .aw/config,
        # and .aw/workflow-artifacts (plus external records_root subdirs if any), leaving
        # <repo>/.aw/state untouched.
        rb_backend = str(ls.get("target_backend") or "repository")
        pre_existing_dirs = ls.get("pre_existing_dirs") or {}
        prune_roots: List[Tuple[Path, bool]] = [
            (
                self.records_dir,
                bool(pre_existing_dirs.get(str(self.records_dir), False)),
            ),
            (self.system_dir, bool(pre_existing_dirs.get(str(self.system_dir), False))),
            (self.config_dir, bool(pre_existing_dirs.get(str(self.config_dir), False))),
            (
                self.workflow_artifacts_dir,
                bool(pre_existing_dirs.get(str(self.workflow_artifacts_dir), False)),
            ),
        ]
        ext_records = self._records_root_for_backend(rb_backend)
        if ext_records.resolve() != self.records_dir.resolve():
            prune_roots.append((ext_records, True))

        for root_dir, existed_before in prune_roots:
            if not root_dir.is_dir():
                continue
            for d in sorted(
                (p for p in root_dir.rglob("*") if p.is_dir()),
                key=lambda p: len(p.parts),
                reverse=True,
            ):
                try:
                    if not any(d.iterdir()):
                        d.rmdir()
                except OSError:
                    pass
            if not existed_before:
                try:
                    if root_dir.is_dir() and not any(root_dir.iterdir()):
                        root_dir.rmdir()
                except OSError:
                    pass

        ls["status"] = "rolled_back"
        ls["last_verified_checkpoint"] = "rolled_back"
        self._save_transaction(tx_data)
        return {"status": "rolled_back", "reversed_moves": len(move_journal)}

    def cleanup_migration(
        self,
        confirm: bool = False,
        fresh_inventory: Optional[Dict[str, Any]] = None,
        fault_injection: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Post-migration cleanup preview or apply.

        Reconciled for move-not-copy (IPD 56feg-jit32 E-05): under the MOVE contract the manifest
        `mappings` sources are already GONE (moved, not copied-and-retained), so this finds
        nothing to remove for moved items and is a safe no-op for them. It remains meaningful
        only for material that still exists at a legacy path (e.g. a `keep`/`defer` leftover the
        operator later chooses to remove), and it still refuses on any legacy source whose hash
        changed since the migration. It never deletes a moved item's (nonexistent) source.
        """
        if fault_injection == "cleanup-refusal":
            raise CleanupError("Cleanup refused: fault injected cleanup-refusal")

        tx = self._load_transaction()
        if not tx or tx.get("status") != "completed":
            raise CleanupError(
                "Cleanup refused: migration transaction is not completed."
            )

        if not self.retention_manifest_file.exists():
            raise CleanupError("Cleanup refused: missing retention manifest.")

        ret_data = json.loads(self.retention_manifest_file.read_text(encoding="utf-8"))
        mappings = ret_data.get("mappings", [])

        # Check for modified or foreign items in legacy sources
        legacy_sources = [Path(item["source"]) for item in mappings]
        would_remove = [str(p) for p in legacy_sources if p.exists() or p.is_symlink()]

        for item in mappings:
            src_p = Path(item["source"])
            # Only FILE sources carry a hash; a directory source is content-guarded in the
            # deletion loop below (Order 04 E-03), not hash-checked here.
            if src_p.is_file() and not src_p.is_symlink():
                cur_hash = _sha256_file(src_p)
                if cur_hash != item.get("hash"):
                    raise CleanupError(
                        f"Cleanup refused: legacy source modified since migration: {src_p}"
                    )

        if not confirm:
            return {
                "status": "preview",
                "would_remove": would_remove,
                "confirm_required": True,
                "message": "Preview only. Pass confirm=True (--confirm) to execute deletion.",
            }

        # The set of manifest-recorded source paths - the ONLY content cleanup may remove
        # (IPD awretrofit Order 04, M01/E-03). Anything at a legacy source path that is NOT in
        # this set is content RE-CREATED after the migration (e.g. a fresh install scaffold, a
        # new local file), which cleanup MUST preserve rather than blindly rmtree.
        manifest_paths = {str(p.resolve()) for p in legacy_sources}
        cleaned_paths: List[str] = []
        refused_paths: List[str] = []
        for src_p in legacy_sources:
            if not (src_p.exists() or src_p.is_symlink()):
                continue
            if src_p.is_file() or src_p.is_symlink():
                # File hash was already re-verified against the manifest above; safe to remove.
                src_p.unlink()
                cleaned_paths.append(str(src_p))
            elif src_p.is_dir():
                # Only remove a directory whose ENTIRE remaining content is manifest-recorded
                # (i.e. re-created content is absent). Never blanket-rmtree with ignore_errors:
                # a directory holding any path this migration did not record is REFUSED and
                # preserved intact, so re-created untracked content survives cleanup.
                foreign = [
                    child
                    for child in src_p.rglob("*")
                    if (child.is_file() or child.is_symlink())
                    and str(child.resolve()) not in manifest_paths
                ]
                if foreign:
                    refused_paths.append(str(src_p))
                    continue
                shutil.rmtree(src_p)
                cleaned_paths.append(str(src_p))

        result: Dict[str, Any] = {"status": "cleaned", "removed": cleaned_paths}
        if refused_paths:
            result["refused"] = refused_paths
            result["message"] = (
                "Some legacy dirs were PRESERVED because they hold content re-created after "
                "migration (not recorded in the retention manifest); remove that content manually "
                "if you intend to delete them."
            )
        return result

    def uninstall_layout(
        self, preserve_records: bool = True, deep_remove_records: bool = False
    ) -> Dict[str, Any]:
        """Perform conservative uninstall preserving config, state, records, and remotes."""
        target_aw = Path(self.target_repo) / ".aw"
        removed_paths: List[str] = []
        preserved_paths: List[str] = []

        system_dir = target_aw / "system"
        if system_dir.exists():
            shutil.rmtree(system_dir, ignore_errors=True)
            removed_paths.append(str(system_dir))

        config_dir = target_aw / "config"
        if config_dir.exists():
            preserved_paths.append(str(config_dir))

        state_dir = target_aw / "state"
        if state_dir.exists():
            preserved_paths.append(str(state_dir))

        records_dir = target_aw / "records"
        if records_dir.exists():
            if deep_remove_records and not preserve_records:
                shutil.rmtree(records_dir, ignore_errors=True)
                removed_paths.append(str(records_dir))
            else:
                preserved_paths.append(str(records_dir))

        return {
            "status": "uninstalled",
            "removed": removed_paths,
            "preserved": preserved_paths,
        }


def _gch_lockfree(args):
    """Lazy wrapper for `git_commit_helper.lockfree_git_argv` (avoids an import cycle at load)."""
    from agent_workflows.git_commit_helper import lockfree_git_argv

    return lockfree_git_argv(args)
