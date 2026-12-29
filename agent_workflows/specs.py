"""`aw specs` owner verbs for the specs tree (Set attnview, Order 02).

Owner-local writes for `.agents/docs/specs/`: `set` (status transition + typed gates + history),
`note` (history append only), and `check` (validate a spec, or all specs, against the frozen
contract). Consumes the Order 01 contracts in ``attention_contract`` and writes atomically via
``artifact_core.atomic_write``. NEVER stages, commits, or pushes git.

Stdlib-only, Python 3.9 (D46). The transition/authority enforcement (spec Section 7, F11) implements
the anti-self-approval floor: ``reviewed -> approved`` requires an interactive human confirmation
(a mechanism an executing agent cannot satisfy autonomously; a bare flag is insufficient), and
``implementing -> implemented`` requires a resolvable evidence citation (an existing
``.agents/plans/executed/`` IPD path), enforced as presence + format + resolvability, not semantic
verification.
"""

from __future__ import annotations

import datetime as _dt
import re
import sys
from pathlib import Path, PurePosixPath
from typing import Any, Dict, List, Optional, Sequence, Tuple

from agent_workflows import artifact_core as core
from agent_workflows import attention_contract as A
from agent_workflows import layout

SPECS_ROOT = ".aw/records/specs"


# --------------------------------------------------------------------------------------
# Output-safety refusal helper (delegates to attention_contract; IPD 16san-yuc91)
# --------------------------------------------------------------------------------------


def _refuse_unsafe_descriptive(
    verb: str,
    flag: str,
    value: Optional[str],
    *,
    bound_length: bool = True,
    prose: bool = False,
) -> Optional[str]:
    """Judge one descriptive value against Section 8.8 output-safety.

    Delegates to attention_contract.refuse_unsafe_descriptive (IPD 16san-yuc91).
    Preserves module-private name for existing call sites and shipped tests.
    """
    return A.refuse_unsafe_descriptive(
        verb, flag, value, bound_length=bound_length, prose=prose
    )


# --------------------------------------------------------------------------------------
# Parsing helpers (front-matter bullets in the metadata block)
# --------------------------------------------------------------------------------------


def _lines(text: str) -> List[str]:
    return text.replace("\r\n", "\n").split("\n")


def _metadata_end(lines: List[str]) -> int:
    """The index of the first `## ` section heading (metadata block is everything before it). Gate and
    status bullets are only recognized in this block, so prose EXAMPLES of `- Gate-*`/`- Status:` inside
    a spec body (e.g. this Set's own spec Section 8.4) are not mistaken for real metadata."""

    for i, line in enumerate(lines):
        if line.startswith("## "):
            return i
    return len(lines)


def _find_status_index(lines: List[str]) -> int:
    from agent_workflows import artifact_meta as _meta

    end = _metadata_end(lines)
    for i in range(end):
        if _meta.spec_status_bullet(lines[i]) is not None:
            return i
    return -1


# --------------------------------------------------------------------------------------
# CLI entrypoints
# --------------------------------------------------------------------------------------


def _spec_files(repo_root: Path) -> List[Path]:
    """Return sorted list of spec file Paths under specs roots.

    Enumeration is RECURSIVE (`rglob`) so that specs placed in subdirectories
    (such as lifecycle status subdirectories `.aw/records/specs/approved/`)
    are visible to `aw specs check` and `_existing_spec_ids`. Previously, a flat
    `glob("*.md")` caused specs in subdirectories to be completely invisible to
    `aw specs check`, which reported conformance having examined zero files.

    Ignored-path filtering via `core.is_ignored_path` / `core.get_ignored_dirs`
    is coupled to this recursive walk: non-recursion previously masked the lack
    of an ignored-path filter because a flat glob cannot descend into ignored
    subdirectories (such as `.aw/records/specs/untracked/`, pre-ignored by the
    shipped `.aw/.gitignore` pattern `records/*/untracked/`). Making the walk
    recursive without this filter would cause gitignored specs to be returned
    and validated, potentially refusing on box-local files that are never committed.

    Skips `README.md`, using `layout.RECORD_SCAN_SKIP_NAMES`.
    De-duplicates by resolved path while returning Path instances.
    """
    from agent_workflows.record_producers import resolve_record_read_paths
    from agent_workflows.project_context import (
        project_records_dir,
        has_stored_records_placement,
    )

    local_specs = project_records_dir(repo_root) / "specs"
    if has_stored_records_placement(repo_root):
        roots = [local_specs]
    else:
        try:
            roots = list(resolve_record_read_paths("specs", target_repo=str(repo_root)))
        except Exception:
            roots = [local_specs]
        if local_specs not in roots:
            roots.append(local_specs)
    # Always include the legacy `.agents/docs/specs` read path for bounded compatibility.
    # resolve_record_read_paths only appends the legacy dir once a migration retention
    # manifest exists; but an UN-migrated repo (the common case until the Order 11
    # self-migration runs) still keeps its specs under `.agents/docs/specs`, and
    # `aw specs check` must continue to see them. Adding it unconditionally is safe: the
    # loop below skips non-existent dirs and dedups.
    legacy = repo_root / ".agents" / "docs" / "specs"
    if legacy not in roots:
        roots.append(legacy)

    # Skip names from layout.RECORD_SCAN_SKIP_NAMES (README.md)
    ignored_dirs = core.get_ignored_dirs(repo_root)
    files: List[Path] = []
    seen_resolved: set = set()
    for r in roots:
        if not r.is_dir() or core.is_ignored_path(r, repo_root, ignored_dirs):
            continue
        for p in r.rglob("*.md"):
            if p.name in layout.RECORD_SCAN_SKIP_NAMES or core.is_ignored_path(
                p, repo_root, ignored_dirs
            ):
                continue
            try:
                key = str(p.resolve())
            except OSError:
                continue
            if key in seen_resolved:
                continue
            seen_resolved.add(key)
            files.append(p)
    return sorted(files)


# Multi-valued metadata keys allowlist (IPD 56riz-wih91 E-01).
# Membership means "repetition is legal". A key absent from the set is treated as
# single-valued and reported as a defect if repeated in the front-matter metadata block.
# The backlog detector needs no such set because backlog's leading metadata block is a
# closed, all-single-valued field block.
SPEC_MULTI_VALUED_KEYS: frozenset[str] = frozenset(
    (
        "Constrained-by",
        "Related",
        "Sources",
        "Evidence",
        "Supersedes",
        "Grounding",
        "Implemented-by",
    )
)


def _repo_root_of(spec_path: Path) -> Path:
    """Walk up from a spec file to the repo root (a dir containing `.aw` or `.agents` or `.git`),
    falling back to spec_path parent. Used to locate the repo root.
    Routes through project_context.record_owner_root first to map records under AW_HOME to their owning repository (backlog 84xug-zov18)."""
    p = (Path.cwd() / spec_path).resolve()
    from agent_workflows import project_context

    owner = project_context.record_owner_root(p)
    if owner is not None:
        return owner

    for anc in [p] + list(p.parents):
        if (
            (anc / ".aw").is_dir()
            or (anc / ".agents").is_dir()
            or (anc / ".git").exists()
        ):
            return anc
    return p.parent if p.is_file() else p


def _single_token(value: Optional[str]) -> Optional[str]:
    """Return ``value`` when it is exactly one whitespace-free token, else None (a bare-enum bullet)."""
    if value is None:
        return None
    parts = str(value).split()
    return parts[0] if len(parts) == 1 else None


# --------------------------------------------------------------------------------------
# Validation (the `check` core; reused by the attention scanner for the specs tree)
# --------------------------------------------------------------------------------------


_RECORDS_SEGMENTS = core.RECORDS_SEGMENTS


def drift_location(path: Path) -> str:
    """The REPO-RELATIVE POSIX location to put in a Drift record for ``path``.

    Delegates to :func:`agent_workflows.artifact_core.repo_relative_posix` with no root (IPD 44sub-qek13).

    attcor `83tuz-din21` E-02: `validate_spec` used to emit ``str(path)`` verbatim, and its two callers
    pass an ABSOLUTE path (`attention._spec_record` and `run_check`'s `_spec_files` list), so a
    machine-local absolute path leaked into `aw attention --check`'s human line and into the JSON
    `location` field. Spec `20260808-73wub-pof77-01-73wub-pof77-attention-registry-and-cross-tree-status` Section 8.5
    requires "repo-relative POSIX paths" and forbids absolute paths outright.

    PURE AND CWD-INDEPENDENT BY CONSTRUCTION, which is why this truncates at a known RECORDS SEGMENT
    instead of relativizing against a root. `validate_spec` is documented pure ("does not read
    anything but the passed text") and Section 8.5 forbids cwd-sensitive output, so neither a
    filesystem climb for the project marker nor a `Path.cwd()` relativization is admissible: the
    first reads the disk, the second makes the same bytes depend on where the command ran from.
    Every real spec lives under `.aw/records/specs/` or the legacy `.agents/docs/specs/`, so cutting
    the string at that segment yields exactly the repo-relative path the sibling record builders
    already pass (`attention._plans_record`, `_research_record`, `_backlog_record`, `_release_record`
    all pass their `rel`).

    FALLBACK, stated because it loses information deliberately: an ABSOLUTE path with no records
    segment (a `aw specs check --path /elsewhere/x.spec.md` on a file outside any records tree) is
    reduced to its FILE NAME. That is the leak-free choice, and the name is sufficient to locate a
    file the operator just named on the command line. A path that is already relative is returned
    unchanged, so a caller passing `Path("s.md")` is unaffected.
    """
    return core.repo_relative_posix(path)


def prose_dash_advisories(path: Path, text: str) -> List[core.Drift]:
    """Emit one spec.prose-dash info advisory per em or en dash in authored prose (spec 26suj-qic41 R-07)."""
    from agent_workflows import prose_dash

    dashes = prose_dash.find_prose_dashes(text)
    loc = drift_location(path)
    out: List[core.Drift] = []
    for line, col, ch in dashes:
        ch_name = "em dash (U+2014)" if ch == "\u2014" else "en dash (U+2013)"
        out.append(
            core.Drift(
                loc,
                "spec.prose-dash",
                f"line {line}, col {col}: prose contains {ch_name} (spec 26suj-qic41 R-07)",
                severity="info",
            )
        )
    return out


def _resolve_spec_roots(
    path: Path, *, repo_root: Optional[Path] = None
) -> tuple[List[Path], Optional[Path]]:
    """Return ``(candidate_records_roots, owner_repo_root)`` for a spec file path.

    Supports canonical ``.aw/records/specs/...``, legacy ``.agents/docs/specs/...``,
    nested status subdirectories under ``specs/``, and companion/home roots via
    ``project_context.record_owner_root``.
    """
    from agent_workflows import project_context as _proj_ctx

    p = Path(path)
    if not p.is_absolute() and repo_root is not None:
        p = Path(repo_root) / p

    candidates: List[Path] = []

    def _add_candidate(cand: Optional[Path]) -> None:
        if cand is None:
            return
        try:
            res = cand.resolve()
        except OSError:
            res = cand
        if res not in candidates:
            candidates.append(res)

    specs_dir: Optional[Path] = None
    for parent in p.parents:
        if parent.name == "specs":
            specs_dir = parent
            break

    if specs_dir is not None:
        if (
            specs_dir.parent.name == "docs"
            and specs_dir.parent.parent.name == ".agents"
        ):
            _add_candidate(specs_dir.parent.parent)
            _add_candidate(specs_dir.parent)
        else:
            _add_candidate(specs_dir.parent)

    owner: Optional[Path] = Path(repo_root).resolve() if repo_root is not None else None
    if owner is None:
        try:
            owner = _proj_ctx.record_owner_root(p.resolve())
        except OSError:
            owner = _proj_ctx.record_owner_root(p)
    if owner is None and candidates:
        rr = candidates[0]
        if rr.name == "records" and rr.parent.name == ".aw":
            owner = rr.parent.parent
        elif rr.name == ".agents":
            owner = rr.parent
        elif rr.name == "docs" and rr.parent.name == ".agents":
            owner = rr.parent.parent
        else:
            for anc in [rr] + list(rr.parents):
                if (
                    (anc / ".aw").is_dir()
                    or (anc / ".agents").is_dir()
                    or (anc / ".git").exists()
                ):
                    owner = anc
                    break
            if owner is None:
                owner = rr

    if owner is not None:
        _add_candidate(_proj_ctx.project_records_dir(owner))
        legacy_agents = owner / ".agents"
        if legacy_agents.is_dir():
            _add_candidate(legacy_agents)

    return candidates, owner


def _records_context(records_root: Path, owner: Optional[Path]) -> Any:
    """Build a LegacyContext pointing ``records`` at ``records_root``."""
    from agent_workflows import artifact_meta as _meta

    rr = records_root.resolve()
    repo = owner.resolve() if owner is not None else rr
    base_ctx = _meta.legacy_context(repo)
    return type(
        "LegacyContext",
        (),
        {
            "logical_roots": {
                "records": str(rr),
                "state": base_ctx.logical_roots["state"],
            },
            "repo_root": repo,
        },
    )()


def companion_log_path(
    path: Path, text: str, *, repo_root: Optional[Path] = None
) -> Optional[Path]:
    """Return the companion ``<records_root>/meta/<id6>.jsonl`` path for ``path``, or ``None``.

    Extracts ``id6`` via ``artifact_meta.read_mirror_id6(text)`` without raising on legacy or
    pure-text inputs. Does not require the log file to exist on disk so callers (such as the
    freeze-time refusal cache) can distinguish absent vs present companion logs.
    """
    from agent_workflows import artifact_meta as _meta

    id6 = _meta.read_mirror_id6(text)
    if not id6 or not core.is_valid_artifact_id(id6):
        return None
    candidates, _owner = _resolve_spec_roots(path, repo_root=repo_root)
    if not candidates:
        return None
    for rr in candidates:
        cand = rr / "meta" / f"{id6}.jsonl"
        if cand.is_file():
            return cand
    return candidates[0] / "meta" / f"{id6}.jsonl"


def read_spec_state(
    path: Path,
    text: str,
    *,
    repo_root: Optional[Path] = None,
) -> tuple[Any, Optional[bool], Optional[str]]:
    """Load a spec's ``(state, has_history, log_error)`` from its companion log if present.

    Extracts ``id6`` via ``artifact_meta.read_mirror_id6(text)``. When
    ``<records_root>/meta/<id6>.jsonl`` exists, reads ``artifact_meta.read`` and
    ``artifact_meta.history`` inside ``artifact_meta.ephemeral_if_uninitialized()``.
    ``MetadataSchemaError`` propagates untouched (spec 45xew-rij49 AC-11). A corrupt or invalid
    companion log returns ``(None, False, <error detail>)`` so validators fail closed cleanly.

    Returns ``(None, None, None)`` when no companion log exists on disk so callers fall back
    to legacy bullet validation.
    """
    from agent_workflows import artifact_meta as _meta

    id6 = _meta.read_mirror_id6(text)
    if id6 and core.is_valid_artifact_id(id6):
        candidates, owner = _resolve_spec_roots(path, repo_root=repo_root)
        for rr in candidates:
            log_path = rr / "meta" / f"{id6}.jsonl"
            if log_path.is_file():
                ctx = _records_context(rr, owner)
                try:
                    with _meta.ephemeral_if_uninitialized():
                        st = _meta.read(id6, project_context=ctx)
                        events = _meta.history(id6, project_context=ctx)
                    return st, bool(events), None
                except ValueError as exc:
                    return None, False, str(exc)
    return None, None, None


SPEC_PLACEHOLDER_TOKENS: Tuple[str, ...] = (
    "TODO",
    "TBD",
    "FIXME",
    "XXX",
    "<placeholder>",
)

_SPEC_PLACEHOLDER_UPPER_RE = re.compile(
    r"(?<![A-Za-z0-9_])(?:TODO(?!\.[mM][dD]\b)|TBD|FIXME|XXX)(?![A-Za-z0-9_])"
)
_SPEC_PLACEHOLDER_ANGLE_RE = re.compile(r"<placeholder>", re.IGNORECASE)
_FENCE_OPEN_RE = re.compile(r"^\s{0,3}(`{3,}|~{3,})")


def _strip_inline_code(line: str) -> str:
    """Remove Markdown inline backtick code spans from one line."""
    out: List[str] = []
    i = 0
    n = len(line)
    while i < n:
        if line[i] == "`":
            j = i
            while j < n and line[j] == "`":
                j += 1
            ticks = j - i
            k = j
            closed = False
            while k < n:
                if line[k] == "`":
                    m = k
                    while m < n and line[m] == "`":
                        m += 1
                    if m - k == ticks:
                        i = m
                        closed = True
                        break
                    k = m
                else:
                    k += 1
            if not closed:
                out.append(line[i:j])
                i = j
        else:
            out.append(line[i])
            i += 1
    return "".join(out)


def _body_start_index(lines: List[str]) -> int:
    """Return the 0-based line index immediately after optional leading YAML front matter."""
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                return i + 1
    return 0


def check_spec_completeness(
    path: Path,
    text: str,
    *,
    repo_root: Optional[Path] = None,
    state: Any = None,
    require_body_section: bool = True,
    validate_structure: bool = True,
) -> List[core.Drift]:
    """Check SPEC-REVIEW-COMPLETE completeness and placeholder invariants for one specification.

    Verifies:
      (a) when ``require_body_section=True`` (post-cutover specs only), a non-empty ``# `` title
          and at least one non-empty body section beyond front matter;
      (b) when ``validate_structure=True``, valid metadata and v2 open-question structure via
          ``validate_spec(..., _skip_completeness=True)`` without recursing; and
      (c) zero bounded authoring placeholder tokens (``TODO`` excluding filenames such as
          ``TODO.md``, ``TBD``, ``FIXME``, ``XXX``, and case-insensitive ``<placeholder>``)
          outside fenced code blocks and inline code spans (post-cutover specs only, emitting
          ``spec.incomplete-placeholder``).

    Pre-cutover specifications (filenames lacking a leading ``YYYYMMDD-`` date or predating
    ``production_checks.spec_requires_requirement_ids``) are grandfathered for body-section and
    placeholder findings.
    """
    loc = drift_location(path)
    drift: List[core.Drift] = []

    if validate_structure:
        struct_drift = validate_spec(
            path,
            text,
            state=state,
            repo_root=repo_root,
            _skip_completeness=True,
        )
        drift.extend(struct_drift)
        eff_repo = repo_root
        if eff_repo is None:
            _candidates, owner = _resolve_spec_roots(path, repo_root=None)
            eff_repo = owner
        if eff_repo is not None:
            drift.extend(
                _check_spec_v2_open_questions(
                    path, text, repo_root=eff_repo, existing_drift=drift
                )
            )

    from agent_workflows import production_checks as _pc

    if not _pc.spec_requires_requirement_ids(path.name, repo_root=repo_root):
        return drift

    raw = (text or "").lstrip("\ufeff")
    lines = _lines(raw)
    start_idx = _body_start_index(lines)

    has_title = False
    in_body_section = False
    has_nonempty_body_section = False
    fence_char: Optional[str] = None
    fence_len = 0

    for idx in range(start_idx, len(lines)):
        line = lines[idx]
        lineno = idx + 1
        if fence_char is not None:
            close_re = re.compile(
                rf"^\s{{0,3}}{re.escape(fence_char)}{{{fence_len},}}\s*$"
            )
            if close_re.match(line):
                fence_char = None
                fence_len = 0
            elif in_body_section and line.strip():
                has_nonempty_body_section = True
            continue

        m_fence = _FENCE_OPEN_RE.match(line)
        if m_fence is not None:
            marker = m_fence.group(1)
            fence_char = marker[0]
            fence_len = len(marker)
            continue

        if not has_title and line.startswith("# ") and line[2:].strip():
            has_title = True

        if line.startswith("## ") and line[3:].strip():
            heading = line[3:].strip().lower()
            in_body_section = heading != "workflow history"
        elif in_body_section:
            stripped_line = line.strip()
            if (
                stripped_line
                and not stripped_line.startswith("<!--")
                and not stripped_line.startswith("#")
            ):
                has_nonempty_body_section = True

        cleaned = _strip_inline_code(line)
        for m in _SPEC_PLACEHOLDER_UPPER_RE.finditer(cleaned):
            drift.append(
                core.Drift(
                    loc,
                    "spec.incomplete-placeholder",
                    f"line {lineno}: authoring placeholder token {m.group(0)!r} remains",
                )
            )
        for m in _SPEC_PLACEHOLDER_ANGLE_RE.finditer(cleaned):
            drift.append(
                core.Drift(
                    loc,
                    "spec.incomplete-placeholder",
                    f"line {lineno}: authoring placeholder token {m.group(0)!r} remains",
                )
            )

    if require_body_section:
        if not has_title:
            drift.append(
                core.Drift(
                    loc,
                    "spec.incomplete-title",
                    "specification is missing a non-empty `# ` title",
                )
            )
        if not has_nonempty_body_section:
            drift.append(
                core.Drift(
                    loc,
                    "spec.incomplete-body",
                    "specification has no non-empty body section beyond front matter",
                )
            )

    return drift


def _validate_spec_with_state(
    path: Path,
    text: str,
    state: Any,
    *,
    has_history: bool,
    repo_root: Optional[Path] = None,
    _skip_completeness: bool = False,
) -> List[core.Drift]:
    """Validate a log-backed spec from ``state`` plus mirror/leading-bullet checks on ``text``."""
    from agent_workflows import artifact_meta as _meta

    loc = drift_location(path)
    drift: List[core.Drift] = []

    key_counts: Dict[str, int] = {}
    for k, _ in _meta.list_metadata_bullets(text, leading_block_only=True):
        key_counts[k] = key_counts.get(k, 0) + 1
    for k, count in key_counts.items():
        if count > 1 and k not in SPEC_MULTI_VALUED_KEYS:
            drift.append(
                core.Drift(
                    loc,
                    "spec.metadata-bullet-repeated",
                    f"metadata bullet - {k}: appears {count} times",
                )
            )

    stripped = (text or "").lstrip("\ufeff")
    if stripped.startswith("---"):
        try:
            mirror = _meta.parse_artifact_mirror(stripped)
        except ValueError as exc:
            drift.append(
                core.Drift(
                    loc,
                    "attention.missing-status",
                    f"malformed YAML mirror: {exc}",
                )
            )
        else:
            state_id = getattr(state, "id6", None)
            mirror_id = mirror.get("id")
            if state_id and mirror_id != state_id:
                drift.append(
                    core.Drift(
                        loc,
                        "attention.missing-status",
                        f"YAML mirror id {mirror_id!r} != metadata log id {state_id!r}",
                    )
                )
            state_status = getattr(state, "status", None)
            mirror_status = mirror.get("status")
            if state_status and mirror_status != state_status:
                drift.append(
                    core.Drift(
                        loc,
                        "attention.unknown-status",
                        f"YAML mirror status {mirror_status!r} != metadata log status {state_status!r}",
                    )
                )

    drift.extend(validate_spec_state(path, state, has_history=has_history))
    state_status = str(getattr(state, "status", None) or "").strip()
    if not _skip_completeness and state_status in ("to-review", "reviewed"):
        drift.extend(
            check_spec_completeness(
                path,
                text,
                repo_root=repo_root,
                state=state,
                require_body_section=False,
                validate_structure=False,
            )
        )
    return drift


def validate_spec(
    path: Path,
    text: str,
    *,
    state: Any = None,
    has_history: Optional[bool] = None,
    repo_root: Optional[Path] = None,
    _skip_completeness: bool = False,
) -> List[core.Drift]:
    """Return every spec-contract violation for one spec file, as Drift records (rule ids from the
    Order 01 catalog). Log-aware when ``state`` is supplied or a companion ``meta/<id6>.jsonl``
    exists, falling back to legacy bullet-format validation otherwise.

    The Drift ``location`` is the REPO-RELATIVE POSIX path (see `drift_location`), never the
    absolute path the callers pass in: spec Section 8.5 forbids an absolute path on any output
    surface, and both callers here feed absolute paths.
    """

    loc = drift_location(path)

    if state is not None:
        eff_has_history = (
            bool(has_history)
            if has_history is not None
            else bool(
                getattr(state, "last_seq", 0) > 0
                or getattr(state, "last_history_day", None)
            )
        )
        return _validate_spec_with_state(
            path,
            text,
            state,
            has_history=eff_has_history,
            repo_root=repo_root,
            _skip_completeness=_skip_completeness,
        )

    resolved_state, log_has_history, log_error = read_spec_state(
        path, text, repo_root=repo_root
    )
    if log_error is not None:
        return [
            core.Drift(
                loc,
                "attention.unreadable",
                f"corrupt/invalid metadata log: {log_error}",
            )
        ]
    if log_has_history is not None and resolved_state is not None:
        eff_has_history = (
            bool(has_history) if has_history is not None else bool(log_has_history)
        )
        return _validate_spec_with_state(
            path,
            text,
            resolved_state,
            has_history=eff_has_history,
            repo_root=repo_root,
            _skip_completeness=_skip_completeness,
        )

    drift: List[core.Drift] = []

    from agent_workflows import artifact_meta as _meta

    # Duplicate-bullet rule (IPD 56riz-wih91 E-02): count top-level `- Key:` bullets
    # within the metadata block before the first `## ` heading. Keys not in
    # SPEC_MULTI_VALUED_KEYS must appear at most once.
    key_counts: Dict[str, int] = {}
    for k, _ in _meta.list_metadata_bullets(text, leading_block_only=False):
        key_counts[k] = key_counts.get(k, 0) + 1

    for k, count in key_counts.items():
        if count > 1 and k not in SPEC_MULTI_VALUED_KEYS:
            drift.append(
                core.Drift(
                    loc,
                    "spec.metadata-bullet-repeated",
                    f"metadata bullet - {k}: appears {count} times",
                )
            )

    state = _meta.read_text(text, record_type="spec")
    fields = state.fields
    status = _single_token(state.legacy_raw_status)
    if status is None:
        drift.append(
            core.Drift(
                loc, "attention.missing-status", "no bare-enum `- Status:` bullet"
            )
        )
        # cannot validate further status-dependent rules
    elif status not in A.SPEC_STATUSES:
        drift.append(
            core.Drift(
                loc,
                "attention.unknown-status",
                f"status {status!r} not in the spec enum",
            )
        )

    kind = _single_token(fields.get("gate_kind"))
    ref = fields.get("gate_ref") or None
    summary = fields.get("gate_summary") or None
    has_gate = kind is not None or ref is not None or summary is not None
    if status == "deferred":
        if kind is None or ref is None:
            drift.append(
                core.Drift(
                    loc,
                    "attention.gate-missing",
                    "deferred spec lacks Gate-Kind/Gate-Ref",
                )
            )
        else:
            if kind not in A.GATE_KINDS:
                drift.append(
                    core.Drift(
                        loc,
                        "attention.gate-malformed",
                        f"unknown Gate-Kind {kind!r}",
                    )
                )
            elif not A.validate_gate_ref(kind, ref):
                drift.append(
                    core.Drift(
                        loc,
                        "attention.gate-malformed",
                        f"invalid Gate-Ref for {kind}: {ref!r}",
                    )
                )
        if summary is not None and not A.is_safe_descriptive(summary):
            drift.append(
                core.Drift(
                    loc,
                    "attention.unsafe-field",
                    "Gate-Summary is over-length or has control chars/newlines",
                )
            )
    elif has_gate:
        drift.append(
            core.Drift(
                loc,
                "attention.gate-forbidden",
                "gate fields present on a non-deferred spec",
            )
        )

    scope = fields.get("scope")
    if scope is not None and not A.is_safe_prose_descriptive(scope):
        drift.append(
            core.Drift(
                loc,
                "attention.unsafe-field",
                "Scope is over-length or has control chars/newlines",
            )
        )

    spec_summary = fields.get("summary")
    if spec_summary is not None and not A.is_safe_descriptive(spec_summary):
        drift.append(
            core.Drift(
                loc,
                "attention.unsafe-field",
                "Summary is over-length or has control chars/newlines",
            )
        )

    if not _meta.history_records(text).records:
        drift.append(
            core.Drift(
                loc,
                "attention.history-missing",
                "no conformant `## Workflow history` record",
            )
        )

    # xprio Order 13ruc-ras65: an optional `- Priority:` bullet must, WHEN PRESENT, be in the shared
    # backlog.PRIORITIES vocab (imported, not forked). Absent = unprioritized (no finding). Because
    # `aw specs set` re-runs validate_spec and refuses a nonconforming result, this also makes the
    # setter refuse an out-of-vocab `--priority bogus` (byte-identical refuse path).
    priority = _single_token(fields.get("priority"))
    if priority is not None:
        from agent_workflows import backlog as _backlog

        if priority not in _backlog.PRIORITIES:
            drift.append(
                core.Drift(
                    loc,
                    "spec.priority-invalid",
                    f"priority not in {sorted(_backlog.PRIORITIES)}: {priority!r}",
                )
            )

    # wkindname Order 78dur-sej19: an optional `- Work-Kind:` bullet must, WHEN PRESENT, be in the shared
    # backlog.KINDS vocab (imported, not forked). Absent = unclassified (no finding), which is the
    # property that keeps the existing spec corpus from being mass-failed. Because `aw specs set`
    # re-runs validate_spec and refuses a nonconforming result, this also makes the setter refuse an
    # out-of-vocab `--work-kind bogus` (byte-identical refuse path to `--priority bogus`).
    work_kind = _single_token(fields.get("work_kind"))
    if work_kind is not None:
        from agent_workflows import backlog as _backlog

        if work_kind not in _backlog.KINDS:
            drift.append(
                core.Drift(
                    loc,
                    "spec.work-kind-invalid",
                    f"work kind not in {sorted(_backlog.KINDS)}: {work_kind!r}",
                )
            )

    if not _skip_completeness and status in ("to-review", "reviewed"):
        drift.extend(
            check_spec_completeness(
                path,
                text,
                repo_root=repo_root,
                state=state,
                require_body_section=False,
                validate_structure=False,
            )
        )

    return drift


def validate_spec_state(
    path: Path, state: Any, *, has_history: bool
) -> List[core.Drift]:
    """Return every spec-contract violation for one log-backed spec from `artifact_meta.State`.

    Pure validator for metadata-v2 specifications whose authoritative status, gates, optional
    vocabularies, and workflow history live in `meta/<id6>.jsonl` rather than Markdown front-matter
    bullets. Emits the same rule IDs and repo-relative POSIX locations (`drift_location(path)`) as
    `validate_spec`.
    """

    loc = drift_location(path)
    drift: List[core.Drift] = []

    raw_status = getattr(state, "status", None)
    status: Optional[str] = None
    if raw_status is None or not str(raw_status).strip():
        drift.append(
            core.Drift(
                loc,
                "attention.missing-status",
                "missing status in artifact metadata",
            )
        )
    else:
        status = str(raw_status).strip()
        if len(status.split()) != 1 or status not in A.SPEC_STATUSES:
            drift.append(
                core.Drift(
                    loc,
                    "attention.unknown-status",
                    f"status {status!r} not in the spec enum",
                )
            )

    fields = getattr(state, "fields", None) or {}

    def _present_field(key: str) -> Optional[str]:
        raw = fields.get(key)
        if raw is None:
            return None
        val = raw if isinstance(raw, str) else str(raw)
        return None if val == "" else val

    kind = _present_field("gate_kind")
    ref = _present_field("gate_ref")
    summary = _present_field("gate_summary")
    has_gate = kind is not None or ref is not None or summary is not None
    if status == "deferred":
        if kind is None or ref is None:
            drift.append(
                core.Drift(
                    loc,
                    "attention.gate-missing",
                    "deferred spec lacks Gate-Kind/Gate-Ref",
                )
            )
        else:
            if kind not in A.GATE_KINDS:
                drift.append(
                    core.Drift(
                        loc,
                        "attention.gate-malformed",
                        f"unknown Gate-Kind {kind!r}",
                    )
                )
            elif not A.validate_gate_ref(kind, ref):
                drift.append(
                    core.Drift(
                        loc,
                        "attention.gate-malformed",
                        f"invalid Gate-Ref for {kind}: {ref!r}",
                    )
                )
        if summary is not None and not A.is_safe_descriptive(summary):
            drift.append(
                core.Drift(
                    loc,
                    "attention.unsafe-field",
                    "Gate-Summary is over-length or has control chars/newlines",
                )
            )
    elif has_gate:
        drift.append(
            core.Drift(
                loc,
                "attention.gate-forbidden",
                "gate fields present on a non-deferred spec",
            )
        )

    raw_scope = fields.get("scope")
    if raw_scope is not None:
        scope = raw_scope if isinstance(raw_scope, str) else str(raw_scope)
        if not A.is_safe_prose_descriptive(scope):
            drift.append(
                core.Drift(
                    loc,
                    "attention.unsafe-field",
                    "Scope is over-length or has control chars/newlines",
                )
            )

    raw_summary = fields.get("summary")
    if raw_summary is not None:
        spec_summary = raw_summary if isinstance(raw_summary, str) else str(raw_summary)
        if not A.is_safe_descriptive(spec_summary):
            drift.append(
                core.Drift(
                    loc,
                    "attention.unsafe-field",
                    "Summary is over-length or has control chars/newlines",
                )
            )

    if not has_history:
        drift.append(
            core.Drift(
                loc,
                "attention.history-missing",
                "no conformant workflow history record",
            )
        )

    raw_priority = fields.get("priority")
    if raw_priority is not None:
        priority = str(raw_priority).strip()
        if priority:
            from agent_workflows import backlog as _backlog

            if priority not in _backlog.PRIORITIES:
                drift.append(
                    core.Drift(
                        loc,
                        "spec.priority-invalid",
                        f"priority not in {sorted(_backlog.PRIORITIES)}: {priority!r}",
                    )
                )

    raw_work_kind = fields.get("work_kind")
    if raw_work_kind is not None:
        work_kind = str(raw_work_kind).strip()
        if work_kind:
            from agent_workflows import backlog as _backlog

            if work_kind not in _backlog.KINDS:
                drift.append(
                    core.Drift(
                        loc,
                        "spec.work-kind-invalid",
                        f"work kind not in {sorted(_backlog.KINDS)}: {work_kind!r}",
                    )
                )

    return drift


# --------------------------------------------------------------------------------------
# Mutating helpers (atomic single-file writes; no git)
# --------------------------------------------------------------------------------------


def _today() -> str:
    # Deterministic authored-date source: the plans/history convention is a YYYY-MM-DD date. We read it
    # from the caller via --date when provided (tests), else the system date.
    import datetime

    return datetime.date.today().isoformat()


# --------------------------------------------------------------------------------------
# CLI entrypoints
# --------------------------------------------------------------------------------------


def _check_spec_v2_open_questions(
    path: Path,
    text: str,
    *,
    repo_root: Path,
    existing_drift: Sequence[core.Drift],
) -> List[core.Drift]:
    """Validate malformed metadata logs and ``v2`` open questions for one spec (spec 95cah-bic45 R-06).

    Grandfathered legacy Markdown open questions on specs are deliberately ignored here so
    existing specs produce zero new diagnostics.
    """
    from agent_workflows import artifact_meta as _meta
    from agent_workflows import artifact_naming as _naming
    from agent_workflows import ipd_lint as _lint
    from agent_workflows import open_questions as _oq
    from agent_workflows import question_schema as _qschema

    loc = drift_location(path)
    spec_id = _meta.read_mirror_id6(text) or _meta.read_loose_id(text)
    if not spec_id:
        parts = _naming.identity_parts(path.name)
        if parts and parts[3]:
            spec_id = parts[3]
    if not spec_id or not core.is_valid_artifact_id(spec_id):
        return []

    candidates, owner = _resolve_spec_roots(path, repo_root=repo_root)
    log_rr: Optional[Path] = None
    for rr in candidates:
        if (rr / "meta" / f"{spec_id}.jsonl").is_file():
            log_rr = rr
            break
    if log_rr is None:
        return []

    eff_repo = owner if owner is not None else repo_root
    ctx = _records_context(log_rr, eff_repo)
    out: List[core.Drift] = []

    # (a) Detect malformed oq_* or other metadata-log entries via include_invalid=True.
    try:
        qres = _meta.query(id6=spec_id, include_invalid=True, project_context=ctx)
    except Exception as exc:
        if not any(
            d.location == loc and d.rule == "attention.unreadable"
            for d in existing_drift
        ):
            out.append(
                core.Drift(
                    loc,
                    "spec.oq-invalid-log",
                    f"malformed metadata log for {spec_id}: {exc}",
                )
            )
        return out

    for st in qres.rows:
        if getattr(st, "valid", 1) == 0 or getattr(st, "defect", None):
            defect = str(getattr(st, "defect", None) or "invalid metadata log")
            if not any(
                d.location == loc and d.rule == "attention.unreadable"
                for d in existing_drift
            ):
                out.append(
                    core.Drift(
                        loc,
                        "spec.oq-invalid-log",
                        f"malformed metadata log for {spec_id}: {defect}",
                    )
                )
            return out

    # (b) Validate format=="v2" open questions only (leaving legacy Markdown untouched).
    unified = _oq.unified_open_questions(
        eff_repo, path, text, artifact_id=spec_id, project_context=ctx
    )
    v2_oqs = [oq for oq in unified if oq.get("format") == "v2"]
    if not v2_oqs:
        return out

    for oq in v2_oqs:
        qid = str(oq.get("id") or "OQ")
        src = str(oq.get("source_path") or "").strip()
        label = f"{qid} ({src})" if src else qid
        rec = _oq.load_question_record(eff_repo, spec_id, qid, project_context=ctx)
        if rec is not None:
            q_verdict = _qschema.validate_question_v2(rec.question, scope="artifact")
            if not q_verdict.ok:
                for violation in q_verdict.violations:
                    out.append(
                        core.Drift(
                            loc,
                            "spec.oq-invalid-payload",
                            f"{label}: {violation}",
                        )
                    )
            if rec.resolution is not None:
                r_verdict = _qschema.validate_resolution_v2(rec.resolution)
                if not r_verdict.ok:
                    for violation in r_verdict.violations:
                        out.append(
                            core.Drift(
                                loc,
                                "spec.oq-invalid-resolution",
                                f"{label}: {violation}",
                            )
                        )

    for diag in _lint.check_open_questions_list(v2_oqs):
        out.append(core.Drift(loc, diag.code, diag.message))

    return out


def _emit_check_cannot_run(
    args: Any,
    summary: str,
    *,
    human_message: Optional[str] = None,
    diagnostics: Optional[Sequence[Any]] = None,
    next_actions: Optional[Sequence[Any]] = None,
) -> int:
    """Emit a fail-closed EXIT_CANNOT_RUN (exit 2) refusal for `aw specs check`."""
    from agent_workflows.artifact_types import EXIT_CANNOT_RUN
    from agent_workflows.renderers import get_renderer
    from agent_workflows.result_types import CommandResult, select_output

    ctx = select_output(args)
    if ctx.is_agent or ctx.is_json:
        res = CommandResult(
            command="specs check",
            status="cannot-run",
            exit_code=EXIT_CANNOT_RUN,
            summary=summary,
            diagnostics=list(diagnostics or ()),
            next_actions=list(next_actions or ()),
            verified=False,
            complete=False,
        )
        return get_renderer(ctx).emit(res, ctx)
    msg = (
        human_message if human_message is not None else f"aw specs check: {summary}.\n"
    )
    if not msg.endswith("\n"):
        msg += "\n"
    sys.stderr.write(msg)
    return EXIT_CANNOT_RUN


def _refuse_if_nonsurveyable(args: Any, repo_root: Path) -> Optional[int]:
    """Return exit 2 after emitting a refusal if ``repo_root`` is not surveyable, else None."""
    from agent_workflows.project_context import nonsurveyable_root_refusal
    from agent_workflows.result_types import NextAction

    refusal = nonsurveyable_root_refusal(
        "specs check", repo_root, explicit_dir=bool(getattr(args, "dir", None))
    )
    if refusal.may_proceed:
        return None
    next_actions = (
        [
            NextAction(
                command=refusal.next_action.command,
                description=refusal.next_action.description,
            )
        ]
        if refusal.next_action is not None
        else []
    )
    return _emit_check_cannot_run(
        args,
        refusal.summary or "directory is not a surveyable AW project root",
        human_message=refusal.human_message or "",
        diagnostics=None,
        next_actions=next_actions,
    )


def _resolve_check_target(
    args: Any, repo_root: Path, target: str
) -> tuple[Optional[List[Path]], Optional[int]]:
    """Resolve an explicit ``aw specs check <target>`` argument.

    Precedence:
      1. Existing direct file path (``Path(target).is_file()`` or
         ``selectors.resolve_path_selector``), bypassing ``nonsurveyable_root_refusal``
         to preserve the single-file carve-out.
      2. Artifact ID selector (``core.normalize_artifact_id_lookup`` -> ``MATCH_ID6``),
         enforcing ``nonsurveyable_root_refusal`` and refusing unmatched or colliding
         IDs fail-closed at exit 2.
      3. Non-existent non-ID path fallback (``[Path(target)]``) so missing explicit
         file paths continue reporting ``attention.unreadable`` at exit 1.
    """
    from agent_workflows import artifact_meta as _meta
    from agent_workflows import selectors
    from agent_workflows.result_types import Diagnostic

    direct = Path(target)
    try:
        if direct.is_file():
            return [direct], None
    except (OSError, ValueError):
        pass

    try:
        resolved_path = selectors.resolve_path_selector(repo_root, target)
    except (OSError, ValueError):
        resolved_path = None
    if resolved_path is not None:
        return [resolved_path], None

    norm_id = core.normalize_artifact_id_lookup(target)
    if norm_id is not None:
        refusal_rc = _refuse_if_nonsurveyable(args, repo_root)
        if refusal_rc is not None:
            return None, refusal_rc

        with (
            selectors.scan_once(),
            _meta.scan_once(),
            _meta.ephemeral_if_uninitialized(),
        ):
            res = selectors.resolve(
                repo_root,
                "specs",
                norm_id,
                allow=frozenset({selectors.MATCH_ID6}),
            )

        if len(res.paths) == 1:
            return list(res.paths), None

        if len(res.paths) == 0:
            summary = f"no spec matched id6 '{norm_id}'"
            return (
                None,
                _emit_check_cannot_run(
                    args,
                    summary,
                    human_message=f"aw specs check: no spec matched id6 '{norm_id}'.\n",
                    diagnostics=[
                        Diagnostic(
                            location=norm_id,
                            rule="specs.id-not-found",
                            detail=summary,
                            severity="error",
                        )
                    ],
                ),
            )

        locs = [drift_location(p) for p in res.paths]
        summary = (
            f"id6 '{norm_id}' matched multiple specs (collision): {', '.join(locs)}"
        )
        return (
            None,
            _emit_check_cannot_run(
                args,
                summary,
                human_message=f"aw specs check: {summary}.\n",
                diagnostics=[
                    Diagnostic(
                        location=loc,
                        rule="specs.id-collision",
                        detail=summary,
                        severity="error",
                    )
                    for loc in locs
                ],
            ),
        )

    return [direct], None


def run_check(args) -> int:
    from agent_workflows.project_context import resolve_verb_repo_root
    from agent_workflows.renderers import get_renderer
    from agent_workflows.result_types import (
        CommandResult,
        Diagnostic,
        Evidence,
        select_output,
    )

    # Climb to the project root so `aw specs check` works from any subdirectory (Order 06).
    repo_root = resolve_verb_repo_root(getattr(args, "dir", None))
    target = getattr(args, "path", None)
    if target:
        resolved_paths, refusal_rc = _resolve_check_target(args, repo_root, str(target))
        if refusal_rc is not None:
            return refusal_rc
        paths = resolved_paths or []
    else:
        refusal_rc = _refuse_if_nonsurveyable(args, repo_root)
        if refusal_rc is not None:
            return refusal_rc
        paths = _spec_files(repo_root)
    from agent_workflows import artifact_meta as _meta

    drift: List[core.Drift] = []
    with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
        for p in paths:
            try:
                text = p.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                drift.append(
                    # attcor `83tuz-din21` E-02: the unreadable-file path carried the same `str(p)` absolute
                    # leak as `validate_spec`; route it through the same repo-relative helper.
                    core.Drift(
                        drift_location(p),
                        "attention.unreadable",
                        "cannot read/decode spec",
                    )
                )
                continue
            spec_drift = validate_spec(p, text, repo_root=repo_root)
            drift.extend(spec_drift)
            drift.extend(
                _check_spec_v2_open_questions(
                    p, text, repo_root=repo_root, existing_drift=spec_drift
                )
            )
            drift.extend(prose_dash_advisories(p, text))

    exit_code = core.drift_exit_code(drift)
    status = "clean" if exit_code == 0 else "findings"
    summary = (
        f"{len(paths)} specs checked"
        if exit_code == 0
        else f"{len(drift)} finding(s) detected across {len(paths)} specs"
    )

    ctx = select_output(args)
    if ctx.is_agent or ctx.is_json:
        diagnostics = [
            Diagnostic(
                location=d.location,
                rule=d.rule,
                detail=d.detail,
                severity=d.severity or "error",
            )
            for d in drift
        ]
        evidence = [
            Evidence(
                key="specs",
                value={"checked": len(paths), "violations": len(drift)},
                status=status,
            )
        ]
        res = CommandResult(
            command="specs check",
            status=status,
            exit_code=exit_code,
            summary=summary,
            diagnostics=diagnostics,
            evidence=evidence,
            data={"checked": len(paths), "violations": len(drift)},
        )
        return get_renderer(ctx).emit(res, ctx)

    # Human branch
    from agent_workflows import term as _term

    t = _term.Term(
        stream=sys.stdout, color=False if getattr(args, "no_color", False) else None
    )
    if drift:
        for d in drift:
            rule = t.color256(d.rule, 196, bold=True)  # severity red
            sys.stdout.write(f"{d.location}: {rule}: {d.detail}\n")
        sys.stdout.write(f"aw specs check: {summary}.\n")
        sys.stdout.write(
            "Move pipeline metadata/status into a bare-enum `- Status:` bullet and a conformant history; see the specs contract.\n"
        )
    else:
        sys.stdout.write(
            t.color256(f"aw specs check: all specs conform. {summary}.", 46, bold=True)
            + "\n"
        )
    return exit_code


def run_set(args, term=None) -> int:
    """Transition a spec's status (+ typed gates) and append history.

    Thin adapter delegating to status_set.run_set_command with scoped_type="specs"
    (Set setdisp Order 04, IPD 23rag-kut30; governed by spec 24mob-sas93 Section 4.1).
    """
    from agent_workflows import status_set as _status_set

    # 1. Normalize target status and selector tokens
    status = getattr(args, "status", None)
    raw_args = getattr(args, "args", None)
    path = getattr(args, "path", None)

    if raw_args:
        selectors = [str(x) for x in raw_args]
    elif path:
        selectors = [str(path)]
    else:
        selectors = []

    if status is not None:
        cmd_args = [status] + selectors
    else:
        cmd_args = list(selectors)

    # 2. Derive repo_root if not provided
    repo_dir = getattr(args, "dir", None)
    if status is not None:
        if repo_dir:
            repo_root = Path(repo_dir)
        elif selectors:
            repo_root = _repo_root_of(Path(selectors[0]))
        else:
            repo_root = Path.cwd()
    else:
        if repo_dir:
            repo_root = Path(repo_dir)
        else:
            from agent_workflows.project_context import resolve_verb_repo_root

            sel = raw_args[1] if raw_args and len(raw_args) > 1 else None
            if sel and Path(sel).exists():
                repo_root = _repo_root_of(Path(sel))
            else:
                repo_root = resolve_verb_repo_root(None)

    # 3. Default actor to "aw specs" for both spellings; keep _verb_label gated on status is not None
    if (
        getattr(args, "history_date", None) is None
        and isinstance(getattr(args, "date", None), str)
        and getattr(args, "date", "").strip()
    ):
        setattr(args, "history_date", args.date)
    if getattr(args, "actor", None) is None:
        setattr(args, "actor", "aw specs")
    if status is not None:
        if getattr(args, "_verb_label", None) is None:
            setattr(args, "_verb_label", "aw specs set")

    return _status_set.run_set_command(
        cmd_args,
        scoped_type="specs",
        repo_root=repo_root,
        args=args,
        term=term,
    )


def run_migrate(args) -> int:
    """One-time first-normalization of a legacy/free-form spec status to the bare enum.

    Unlike ``set``, this does NOT apply the enum-transition graph or the human-token/evidence floor:
    it is an explicit, human-directed migration of the EXISTING corpus (Order 04), not an ongoing
    lifecycle transition. It replaces the current ``Status`` line (a ``- Status:`` bullet OR a bare
    ``Status:`` body line) with a bare-enum ``- Status:`` bullet in the metadata block, folds any
    trailing status prose into a migration history record, optionally adds ``- Canonical: true``,
    optionally sets typed gate fields (required for ``deferred``), removes a free-form ``- Implemented:``
    line (folded to history), then validates the result and refuses (byte-identical) if it would not
    conform. Writes atomically; never touches git.
    """

    path = Path(args.path)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        sys.stderr.write(f"aw specs migrate: cannot read {path}: {exc}\n")
        return 2
    new = args.status
    if new not in A.SPEC_STATUSES:
        sys.stderr.write(
            f"aw specs migrate: {new!r} is not a spec status {sorted(A.SPEC_STATUSES)}\n"
        )
        return 1
    lines = _lines(text)
    if new == "deferred":
        if (
            not args.gate_kind
            or not args.gate_ref
            or args.gate_kind not in A.GATE_KINDS
            or not A.validate_gate_ref(args.gate_kind, args.gate_ref)
        ):
            sys.stderr.write(
                "aw specs migrate: deferred requires a valid --gate-kind and --gate-ref\n"
            )
            return 1

    from agent_workflows import artifact_meta as _meta

    raw_id = _meta.read_text(text, record_type="spec").id6
    id6 = raw_id if (raw_id and core.is_valid_artifact_id(raw_id)) else None
    repo_root = _repo_root_of(path)
    meta_ctx = _meta.legacy_context(repo_root)
    target_id6 = _meta.file_id6(path, id6)

    prior_state = None
    prior_events: List[Dict[str, object]] = []
    log_path = Path(meta_ctx.logical_roots["records"]) / "meta" / f"{target_id6}.jsonl"
    if log_path.is_file():
        try:
            raw_lines = log_path.read_text(encoding="utf-8").splitlines(keepends=True)
            if raw_lines:
                prior_events = [_meta.decode_line(ln) for ln in raw_lines if ln.strip()]
                prior_state, _, _, _ = _meta.replay(
                    target_id6,
                    "spec",
                    raw_lines,
                    records_root=Path(meta_ctx.logical_roots["records"]),
                    migration_import=True,
                )
        except Exception:
            prior_state = None
            prior_events = []

    # Capture the old status prose (from an in-front `- Status:` bullet, a bare `Status:` line,
    # or the companion metadata log) and any `implemented` value for the migration history record.
    old_prose = None
    status_bullet_idx = _find_status_index(lines)
    if status_bullet_idx >= 0:
        old_prose = lines[status_bullet_idx][len("- Status:") :].strip()
    else:
        for key, value in _meta.list_metadata_bullets(text, leading_block_only=False):
            if key == "Status":
                old_prose = value.strip()
                break
        if old_prose is None:
            for line in lines:
                if line.startswith("Status:"):
                    old_prose = line[len("Status:") :].strip()
                    break
        if old_prose is None and prior_state is not None and prior_state.status:
            old_prose = str(prior_state.status).strip()

    implemented_prose = None
    for line in lines:
        if line.startswith("- Implemented:"):
            implemented_prose = line[len("- Implemented:") :].strip()
            break
    if implemented_prose is None and prior_state is not None:
        raw_impl = prior_state.fields.get("implemented")
        if raw_impl is not None and str(raw_impl).strip():
            implemented_prose = str(raw_impl).strip()

    date = getattr(args, "date", None) or core.utc_history_date()
    hist_msg = f"normalized status to `{new}`"
    if old_prose:
        hist_msg += f" (was: {A.escape_detail(old_prose)[:160]})"
    if implemented_prose:
        hist_msg += (
            f"; folded Implemented line: {A.escape_detail(implemented_prose)[:160]}"
        )

    from agent_workflows.status_set import same_status_message_is_duplicate

    is_dup = same_status_message_is_duplicate(
        text,
        status="migrated",
        date=date,
        message=hist_msg,
        history_events=prior_events or None,
    )
    trans_ev: Dict[str, object] = {"op": "transition", "to": new}
    if prior_state is not None and prior_state.status is not None:
        trans_ev["from"] = prior_state.status
    if not is_dup:
        trans_ev["message"] = hist_msg
    events: List[Dict[str, object]] = [trans_ev]

    set_fields: Dict[str, object] = {}
    if getattr(args, "canonical", False):
        set_fields["canonical"] = "true"
    if new == "deferred":
        set_fields["gate_kind"] = args.gate_kind
        set_fields["gate_ref"] = args.gate_ref
        if getattr(args, "gate_summary", None):
            set_fields["gate_summary"] = args.gate_summary
    if set_fields:
        events.append({"op": "set", "fields": set_fields})
    events.append({"op": "unset", "fields": ["implemented"]})

    try:
        preview = _meta.append(
            target_id6,
            events,
            dry_run=True,
            project_context=meta_ctx,
            actor={"tool": "aw specs"},
            migration_import=True,
        )
    except ValueError as exc:
        sys.stderr.write(f"aw specs migrate: {exc}\n")
        return 1
    residual = validate_spec_state(path, preview.get("state"), has_history=True)
    if residual:
        sys.stderr.write(
            "aw specs migrate: the resulting spec would not conform; refused (file unchanged):\n"
        )
        for d in residual:
            sys.stderr.write(f"  {d.rule}: {d.detail}\n")
        return 1
    res = _meta.append(
        target_id6,
        events,
        project_context=meta_ctx,
        actor={"tool": "aw specs"},
        migration_import=True,
    )
    if not res.get("committed"):
        sys.stderr.write(
            f"aw specs migrate: {res.get('error') or 'the write failed'}\n"
        )
        return 1
    sys.stdout.write(f"aw specs migrate: {path} -> {new}\n")
    return 0


def run_note(args) -> int:
    """Append a note event to a spec metadata log without changing its status.

    Resolves the target spec from ``args.path`` (falling back to ``args.selector`` when
    ``args.path`` is ``None`` or whitespace-only) through ``selectors.resolve(repo_root, "specs", target)``
    using ``project_context.resolve_verb_repo_root(getattr(args, "dir", None))``. Accepts canonical
    10-character identifiers (including uppercase and compact hyphen-less forms), legacy 6-character
    identifiers, setids, filenames, bare stems, unique filename substrings, and direct absolute,
    repo-relative, or records-relative paths. Refuses empty or newline-bearing selectors, empty or
    unsafe ``--message`` values, rejected selector kinds, unmatched or ambiguous selectors,
    unreadable files, and ID-less direct paths at exit ``2`` without modifying any file or metadata
    log. Preserves note deduplication for identical date and message values and exits ``0`` without
    changing status or moving files.
    """
    raw_target = getattr(args, "path", None)
    if raw_target is None or not str(raw_target).strip():
        raw_target = getattr(args, "selector", None)
    target = str(raw_target).strip(" \t") if raw_target is not None else ""
    if not target or not target.strip():
        sys.stderr.write(
            "aw specs note: a selector (id6, filename, or path) is required\n"
        )
        return 2
    if "\n" in target or "\r" in target:
        sys.stderr.write(f"aw specs note: no such spec: {target!r}\n")
        return 2

    # E-03 (IPD 61map-sum98): Line-integrity guard for --message
    raw_msg = getattr(args, "message", None)
    if raw_msg is not None:
        _msg_err = _refuse_unsafe_descriptive(
            "aw specs note", "--message", raw_msg, bound_length=False
        )
        if _msg_err:
            sys.stderr.write(f"{_msg_err}\n")
            return 2
    msg = (raw_msg or "").strip()
    if not msg:
        sys.stderr.write("aw specs note: --message is required (the note to record)\n")
        return 2

    from agent_workflows import selectors as _sel
    from agent_workflows.project_context import resolve_verb_repo_root

    repo_root = resolve_verb_repo_root(getattr(args, "dir", None))
    res = _sel.resolve(repo_root, "specs", target)
    if res.rejected_kind is not None:
        sys.stderr.write(
            f"aw specs note: this verb does not accept a {res.rejected_kind} selector: {target}\n"
        )
        return 2
    if not res.paths:
        sys.stderr.write(f"aw specs note: no such spec: {target}\n")
        return 2
    if len(res.paths) > 1:
        cand = "\n  ".join(str(p) for p in res.paths)
        sys.stderr.write(
            f"aw specs note: selector '{target}' is ambiguous ({res.kind}); candidates:\n  {cand}\n"
        )
        return 2

    path = res.paths[0]
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        sys.stderr.write(f"aw specs note: cannot read {path}: {exc}\n")
        return 2

    date = getattr(args, "date", None) or core.utc_history_date()
    from agent_workflows import artifact_meta as _meta
    from agent_workflows.status_set import same_status_message_is_duplicate

    raw_id = _meta.read_text(text, record_type="spec").id6
    id6 = raw_id if (raw_id and core.is_valid_artifact_id(raw_id)) else None
    meta_ctx = _meta.legacy_context(_repo_root_of(path))
    try:
        target_id6 = _meta.file_id6(path, id6)
    except ValueError as exc:
        sys.stderr.write(f"aw specs note: {exc}\n")
        return 2
    _log_history: Optional[List[Dict[str, object]]] = None
    try:
        _log_history = _meta.history(target_id6, project_context=meta_ctx)
    except Exception:
        _log_history = None

    if not same_status_message_is_duplicate(
        text,
        status="note",
        date=date,
        message=msg,
        history_events=_log_history,
    ):
        try:
            note_res = _meta.append(
                target_id6,
                [{"op": "note", "message": msg}],
                project_context=meta_ctx,
                actor={"tool": "aw specs"},
            )
        except ValueError as exc:
            sys.stderr.write(f"aw specs note: {exc}\n")
            return 2
        if not note_res.get("committed"):
            sys.stderr.write(
                f"aw specs note: {note_res.get('error') or 'the write failed'}\n"
            )
            return 1
    sys.stdout.write(f"aw specs note: appended a note event to {path}\n")
    return 0


def _existing_spec_ids(repo_root: Path) -> set:
    """Every id6 already present in a spec's `- Id:` metadata (collision set for minting)."""
    from agent_workflows import artifact_meta as _meta

    ids: set = set()
    for p in _spec_files(repo_root):
        try:
            spec_text = p.read_text(encoding="utf-8")
            raw_id = (
                _meta.read_mirror_id6(spec_text)
                or _meta.read_text(spec_text, record_type="spec").id6
            )
        except (OSError, UnicodeDecodeError):
            continue
        if raw_id and core.is_valid_artifact_id(raw_id):
            ids.add(raw_id)
    return ids


def _new_spec_body(title: str, summary: str) -> str:
    """Build the Markdown body prose for a new spec (title, pointer, optional Scope section)."""
    body = f"# Spec: {title}\n\n{core.writing_standard_pointer('spec')}\n"
    if summary:
        body += f"\n## Scope\n\n{summary}\n"
    else:
        body += "\n"
    return body


def _specs_root(repo_root: Path) -> Path:
    """Prefer an existing `.aw/records/specs`, else the legacy `.agents/docs/specs`."""
    from agent_workflows.project_context import project_records_dir

    new = project_records_dir(repo_root) / "specs"
    if new.exists():
        return new
    legacy = repo_root / ".agents" / "docs" / "specs"
    if legacy.exists():
        return legacy
    return new


class _SpecContainmentRefusal(Exception):
    """Internal control-flow exception for destination-containment refusals inside allocate_and_create."""

    def __init__(self, err_msg: str, *, machine_msg: str) -> None:
        super().__init__(err_msg)
        self.err_msg = err_msg
        self.machine_msg = machine_msg


def run_new(args) -> int:
    """Create a forward-conforming clustered specification (spec 76yeh-wib20 R2/R3/R4.2).

    Validates all inputs (including optional raw ``--set``) before locking or allocating, allocates
    an artifact id through ``artifact_core.allocate_and_create``, derives a letter-first mnemonic
    ``<setid>`` when ``--set`` is omitted, writes ``YYYYMMDD-<mnemonic>-01-<id>-<slug>.spec.md``
    with its YAML front-matter mirror and companion metadata log, and preserves destination
    containment checks on both dry-run and ``--apply``.
    """
    from agent_workflows import artifact_meta as _meta
    from agent_workflows import artifact_naming as _naming
    from agent_workflows import config as _config
    from agent_workflows import record_placement as _placement
    from agent_workflows.project_context import resolve_verb_repo_root
    from agent_workflows.renderers import emit_usage_refusal, get_renderer
    from agent_workflows.result_types import (
        Change,
        CommandResult,
        select_output,
    )

    repo_root = resolve_verb_repo_root(getattr(args, "dir", None))
    title = (getattr(args, "title", None) or "").strip()
    slug_arg = getattr(args, "slug", None)
    summary = (getattr(args, "summary", None) or "").strip()
    ctx = select_output(args)

    def _refuse(err_msg: str, machine_msg: Optional[str] = None) -> int:
        msg = err_msg.strip()
        sys.stderr.write(f"{msg}\n")
        m_msg = (
            machine_msg
            if machine_msg is not None
            else msg.removeprefix("aw specs new: ")
        )
        return emit_usage_refusal(
            "specs new",
            m_msg,
            "aw specs new --help",
            ctx,
        )

    if not title:
        return _refuse("aw specs new: --title is required")

    # E-02 (IPD 61map-sum98): Refuse unsafe descriptive values for --title and --summary before allocating.
    _raw_title = getattr(args, "title", None)
    _title_err = _refuse_unsafe_descriptive("aw specs new", "--title", _raw_title)
    if _title_err:
        return _refuse(_title_err)

    _raw_summary = getattr(args, "summary", None)
    if _raw_summary is not None:
        _summary_err = _refuse_unsafe_descriptive(
            "aw specs new", "--summary", _raw_summary, prose=True
        )
        if _summary_err:
            return _refuse(_summary_err)

    # Validate raw unstripped --set before locking or allocating (spec 76yeh-wib20 R2).
    raw_set = getattr(args, "set", None)
    _set_err, _set_warn = _config.validate_setid_for_authoring(
        repo_root, raw_set, verb="aw specs new"
    )
    if _set_err:
        return _refuse(_set_err)
    explicit_set: Optional[str] = raw_set if raw_set else None

    # Validate optional --order (default 1, bounds 0..999) before allocating (spec 37jip-mej96 R-91).
    raw_order = getattr(args, "order", None)
    if raw_order is None:
        order_int = 1
    elif isinstance(raw_order, bool) or not isinstance(raw_order, int):
        return _refuse(
            f"aw specs new: --order must be an integer between 0 and 999 (got {raw_order!r})"
        )
    elif raw_order < 0 or raw_order > 999:
        return _refuse(
            f"aw specs new: --order must be between 0 and 999 (got {raw_order})"
        )
    else:
        order_int = raw_order

    slug = core.kebab_slug(slug_arg or title, 60, "spec")

    # E-01 (IPD 33coy-xiy45): Validate --date format and calendar validity before allocating.
    # Ported from prompts.run_new: the regex check validates the YYYY-MM-DD lexical format.
    # The regex is a format check, not a calendar check (it accepts e.g. 9999-99-99).
    # Per OQ-01, validate format first, then calendar validity via datetime.date.fromisoformat,
    # refusing both with exit 2 and the same message shape.
    explicit_date = getattr(args, "date", None)
    if explicit_date is not None:
        date_iso = explicit_date.strip()
    else:
        # DECISIONS.md D55: Human-facing timestamps use LOCAL time, so the filename prefix remains local.
        # The create event's `at` (UTC, spec 4.2b) is the record's history timestamp.
        date_iso = _today()

    if not re.match(r"\A\d{4}-\d{2}-\d{2}\Z", date_iso):
        return _refuse(f"aw specs new: --date must be YYYY-MM-DD (got {date_iso!r})")
    try:
        _dt.date.fromisoformat(date_iso)
    except ValueError:
        return _refuse(f"aw specs new: --date must be YYYY-MM-DD (got {date_iso!r})")

    if _set_warn:
        sys.stderr.write(f"note: {_set_warn}\n")

    date_compact = date_iso.replace("-", "")
    apply = bool(getattr(args, "apply", False))
    body = _new_spec_body(title, summary)
    base_ctx = _meta.legacy_context(repo_root)
    short_desc: Optional[str] = None
    if (
        summary
        and _refuse_unsafe_descriptive("aw specs new", "--summary", summary) is None
    ):
        short_desc = summary

    existing_ids = _existing_spec_ids(repo_root)
    if explicit_set:
        existing_ids = existing_ids | {explicit_set}

    def _create(allocated_id: str) -> tuple[Path, str, str]:
        if explicit_set:
            set_id = explicit_set
        else:
            set_id = _naming.derive_mnemonic_set_id(
                slug_arg or title,
                default="spec",
                forbidden_ids=core.global_artifact_ids(repo_root)
                | existing_ids
                | {allocated_id},
            )
        filename = _naming.build_clustered_name(
            date=date_compact,
            set_id=set_id,
            order=order_int,
            id6=allocated_id,
            slug=slug,
            artifact_type="spec",
        )
        dest = _placement.resolve_creation_path(
            "specs", "draft", filename, repo_root=repo_root
        )

        # E-02 (IPD 33coy-xiy45): Destination-containment assertion (defense-in-depth).
        # Derive boundary from record_placement.resolve_type_dir to support both modern and legacy layouts.
        # Uses Path.relative_to with ValueError as the escape signal (same idiom as
        # check_engine.resolve_evidence_artifact). Checked on both dry-run and --apply before write.
        specs_dir = _placement.resolve_type_dir("specs", repo_root=repo_root)
        try:
            resolved_dest = dest.resolve()
            resolved_specs_dir = specs_dir.resolve()
            resolved_dest.relative_to(resolved_specs_dir)
            if resolved_dest == resolved_specs_dir:
                raise ValueError(
                    "destination matches records root rather than a record inside it"
                )
        except ValueError:
            from agent_workflows.agent_schema import normalize_repo_path

            norm_dest = normalize_repo_path(dest, repo_root)
            norm_specs_dir = normalize_repo_path(specs_dir, repo_root)
            raise _SpecContainmentRefusal(
                f"aw specs new: destination {dest} escapes records tree {specs_dir}",
                machine_msg=f"destination {norm_dest} escapes records tree {norm_specs_dir}",
            )

        records_root = resolved_specs_dir.parent
        create_ctx = type(
            "LegacyContext",
            (),
            {
                "logical_roots": {
                    "records": str(records_root),
                    "state": base_ctx.logical_roots["state"],
                },
                "repo_root": Path(repo_root).resolve(),
            },
        )()
        rel_dest = resolved_dest.relative_to(records_root).as_posix()
        spec_fields: Dict[str, object] = {
            "status": "draft",
            "title": title,
            "set": set_id,
            "order": order_int,
            "author": "aw specs new",
        }
        if short_desc is not None:
            spec_fields["short_description"] = short_desc
        preview = _meta.create(
            allocated_id,
            "spec",
            spec_fields,
            body,
            destination=rel_dest,
            dry_run=not apply,
            project_context=create_ctx,
            actor={"tool": "aw specs"},
            message=summary or title,
        )
        return dest, set_id, str(preview["text"])

    try:
        id6, created = core.allocate_and_create(
            repo_root,
            _create,
            existing=existing_ids,
            dry_run=not apply,
        )
        if not apply:
            created = _create(id6)
    except _SpecContainmentRefusal as exc:
        return _refuse(exc.err_msg, machine_msg=exc.machine_msg)
    except core.ArtifactIdAllocationError as exc:
        sys.stderr.write(f"aw specs new: {exc}\n")
        if ctx.is_agent or ctx.is_json:
            res = CommandResult(
                command="specs new",
                status="cannot-run",
                exit_code=2,
                summary=str(exc),
            )
            return get_renderer(ctx).emit(res, ctx)
        return 2

    dest, _set_id, rendered = created

    if not apply:
        if ctx.is_agent or ctx.is_json:
            res = CommandResult(
                command="specs new",
                status="clean",
                exit_code=0,
                summary=f"would write {dest}",
                changes=[Change(path=str(dest), kind="create", applied=False)],
                data={"path": str(dest), "id": id6},
                verified=True,
                complete=True,
            )
            return get_renderer(ctx).emit(res, ctx)
        sys.stdout.write(f"--- would write {dest} ---\n{rendered}")
        return 0

    if ctx.is_agent or ctx.is_json:
        res = CommandResult(
            command="specs new",
            status="clean",
            exit_code=0,
            summary=f"wrote {dest}",
            changes=[Change(path=str(dest), kind="create", applied=True)],
            data={"path": str(dest), "id": id6},
            verified=True,
            complete=True,
        )
        return get_renderer(ctx).emit(res, ctx)

    sys.stdout.write(f"aw specs new: wrote {dest}\n")
    return 0


def _spec_repo_root(spec_path: Path, *, repo_root: Optional[Path] = None) -> Path:
    """Return the owning target repository root for a specification file.

    Uses ``repo_root`` when provided; otherwise resolves ``spec_path`` through
    ``project_context.record_owner_root`` (mapping companion and ``AW_HOME`` records back
    to their owning repository) before falling back to walking ancestor markers.
    """
    if repo_root is not None:
        return Path(repo_root).resolve()

    resolved = (Path.cwd() / spec_path).resolve()
    from agent_workflows import project_context

    owner = project_context.record_owner_root(resolved)
    if owner is not None:
        return owner

    for parent in resolved.parents:
        if (
            (parent / ".git").exists()
            or (parent / ".aw").is_dir()
            or (parent / ".agents").is_dir()
        ):
            return parent
    return Path(".")


def _review_attestation_refusal(
    spec_path: Path, text: str, *, repo_root: Optional[Path] = None
) -> Optional[str]:
    """The refusal MESSAGE for a `->reviewed` transition with no conforming review record, or None.

    revsweep `27xuw-yag50` E-04. TWO SURFACES SHARE THIS FUNCTION, and that is the whole point: `run_set`
    (the `--status` spelling) and `status_set.validate_transition_allowed` (the positional spelling)
    both call it, so the refusal a user meets is byte-identical whichever spelling they chose. The
    JUDGEMENT is not made here either - it is delegated to `review_findings.review_attestation_missing`,
    the single predicate `aw check` also consults - so this function owns only the wording and the
    recovery command.

    A refusal that does not name its cause AND its recovery is the failure mode this repository's
    refusals exist to avoid, so the message states which spec, why the record is unacceptable
    (absent / unparseable / wrong type), and the exact next command.

    Never raises: an unreadable reviews tree yields a refusal reason rather than an exception, which
    is the fail-closed direction for an attestation (an attestation we cannot verify is not one).
    """
    from agent_workflows import artifact_meta as _meta
    from agent_workflows import review_findings as _rf

    id6 = _meta.read_mirror_id6(text or "") or _meta.read_loose_id(text or "") or ""
    eff_repo_root = _spec_repo_root(spec_path, repo_root=repo_root)
    try:
        missing = _rf.review_attestation_missing(eff_repo_root, id6, "spec")
    except Exception as exc:  # pragma: no cover - defensive; see docstring
        missing = "the reviews tree could not be read ({0})".format(exc)
    if missing is None:
        return None
    return (
        "aw specs set: to-review -> reviewed requires evidence that a review OCCURRED, namely a "
        "conforming review record naming this spec as its `- Subject-Id:`; refused (file unchanged).\n"
        "  reason: {0}\n"
        "  recovery: run the spec review (`/aw-spec-review {1}`), which writes "
        ".aw/records/reviews/<...>.review.md with `- Subject-Id: {2}` and `- Subject-Type: spec`, "
        "then re-run this command.\n"
        "  note: this proves a review happened and was recorded. It does NOT prove the review was "
        "thorough.\n".format(missing, spec_path, id6 or "<spec-id6>")
    )


def _evidence_resolvable(
    spec_path: Path, evidence: str, *, repo_root: Optional[Path] = None
) -> bool:
    """`implemented` evidence must be a resolvable citation: an existing executed-IPD path.

    Delegates safety, containment, and external-records-root resolution to
    ``check_engine.resolve_evidence_artifact`` and ``check_engine._resolve_evidence_candidate``,
    then enforces that the resolved target is an existing file strictly under an executed
    plans tree (``.aw/records/plans/executed/`` or legacy ``.agents/plans/executed/``).
    """
    from agent_workflows import check_engine as _ce

    if not evidence or not A.is_safe_descriptive(evidence):
        return False
    norm = evidence.replace("\\", "/").strip()
    if (
        not norm
        or norm.startswith("/")
        or (len(norm) >= 2 and norm[1] == ":")
        or ".." in PurePosixPath(norm).parts
    ):
        return False
    eff_repo_root = _spec_repo_root(spec_path, repo_root=repo_root)
    if not _ce.resolve_evidence_artifact(eff_repo_root, norm):
        return False
    resolved = _ce._resolve_evidence_candidate(eff_repo_root, norm)
    if resolved is None:
        return False
    candidate, logical_parts = resolved
    if not candidate.is_file():
        return False
    return (
        len(logical_parts) >= 5
        and logical_parts[:4] == (".aw", "records", "plans", "executed")
    ) or (
        len(logical_parts) >= 4
        and logical_parts[:3] == (".agents", "plans", "executed")
    )


def _deferred_ids_refusal(spec_path: Path, text: str) -> Optional[str]:
    """The refusal MESSAGE for a `->implemented` transition if spec still declares [Deferred] IDs, or None.

    Governed by spec 72wad-nit19 Section 6.5, R-8, R-9, and AC-10 (IPD 36mam-wuz77).
    """
    from agent_workflows import artifact_meta as _meta
    from agent_workflows import production_checks as _pc

    spec_id = (
        _meta.read_mirror_id6(text or "")
        or _meta.read_loose_id(text or "")
        or spec_path.name
    )
    try:
        markers = _pc.parse_spec_id_markers(text or "")
    except Exception:
        markers = {}
    deferred = sorted(k for k, v in markers.items() if v == "Deferred")
    if not deferred:
        return None
    deferred_str = ", ".join(deferred)
    return (
        f"cannot transition spec {spec_id} to implemented: declared requirement or acceptance "
        f"item(s) remain marked [Deferred]: {deferred_str} (spec 72wad-nit19 Section 6.5 / R-9 / AC-10).\n"
        f"  remedy: remove each [Deferred] marker and plan the ID, or delete the requirement from the spec."
    )
