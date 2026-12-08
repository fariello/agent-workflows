"""Shared area-agnostic core for .agents/ artifact organization (Set plans-adopter, Order 01).

This module OWNS the primitives that are common to EVERY growing `.agents/` artifact tree, so each
area (research, plans, and later prompts/comms/walkthroughs) reuses ONE definition instead of
forking:

* the stable, greppable ``<id6>`` primitive (6-char base36 lowercase) + validators + generator;
* the weekly-shard date math (``YYYYMM-Www``);
* the tracked-text scan-root iteration + atomic write + tracked ``git mv`` helpers;
* an area-parameterized dangling-citation detector (the caller supplies the scan roots + a
  current-id resolver + a citation matcher, so the SAME detector serves research ids and plan ids);
* a generic drift record + the ``--agent`` / exit-code conventions used by every ``--check`` gate.

It is pure and stdlib-only (zero runtime dependencies, D46), Python 3.9 compatible, and has no
side effects beyond the explicit filesystem helpers (`atomic_write`, `git_mv`) that a caller
invokes deliberately. Area-SPECIFIC things (filename grammar, kind/model vocab, frontmatter schema,
the concrete manifest entry/render) stay in each area's module; only the area-agnostic shape lives
here (research-org DECISIONS D123; plans-adopter spec 20260808-94sey-nek58-01 Section 4.1).
"""

from __future__ import annotations

import contextlib
import datetime
import functools
import os
import re
import secrets
import stat
import subprocess
import tempfile
import time
from pathlib import Path
from typing import (
    TYPE_CHECKING,
    Any,
    Callable,
    Iterable,
    Iterator,
    List,
    NamedTuple,
    Optional,
    Sequence,
    Set,
    Tuple,
)

from agent_workflows import layout

if TYPE_CHECKING:
    from agent_workflows.result_types import CommandResult

# --------------------------------------------------------------------------------------
# Identity: the stable, greppable artifact IDs (`id10` and legacy `id6`; spec 76yeh-wib20 R1)
# --------------------------------------------------------------------------------------

ID6_ALPHABET = "0123456789abcdefghijklmnopqrstuvwxyz"  # base36 lowercase
ID6_LENGTH = 6

# Alphabets for uniform MNCuVCu-CuVCuMN (`id10`) generation (spec 76yeh-wib20 R1, R3.1).
ID10_LEADING_DIGITS = "123456789"
ID10_DIGITS = "0123456789"
ID10_CONSONANTS = "bcdfghjkmnpqrstvwxyz"
ID10_VOWELS = "aeiou"


class ArtifactIdAllocationError(RuntimeError):
    """Raised when artifact ID allocation fails due to retry exhaustion or lock timeout."""


# Unanchored single-source pattern bodies so downstream modules import them instead of
# duplicating regex literals. ID10_PATTERN matches MNCuVCu-CuVCuMN (M in 1-9, N in 0-9,
# Cu = lowercase ASCII consonant excluding l, V = lowercase ASCII vowel aeiou).
ID10_PATTERN = (
    r"[1-9][0-9][b-df-hj-kmnp-tv-z][aeiou][b-df-hj-kmnp-tv-z]"
    r"-[b-df-hj-kmnp-tv-z][aeiou][b-df-hj-kmnp-tv-z][1-9][0-9]"
)
ID6_PATTERN = r"[0-9a-z]{6}"
# ID10_PATTERN precedes ID6_PATTERN so dual-format consumers always match the 11-char
# hyphenated form before the 6-char legacy form.
ARTIFACT_ID_PATTERN = rf"(?:{ID10_PATTERN}|{ID6_PATTERN})"

# An id token in isolation (exact ASCII whole-string match; \A...\Z rejects trailing newlines).
ID6_RE = re.compile(rf"\A{ID6_PATTERN}\Z", re.ASCII)
ID10_RE = re.compile(rf"\A{ID10_PATTERN}\Z", re.ASCII)
ARTIFACT_ID_RE = re.compile(rf"\A{ARTIFACT_ID_PATTERN}\Z", re.ASCII)

# An id token as a word inside a filename or prose. ``\b`` treats ``-`` as a boundary, so a
# ``-`` delimited id in ``...-k7m2xq-...`` and a bare ``k7m2xq`` in prose both match.
ID6_WORD_RE = re.compile(rf"\b{ID6_PATTERN}\b")

# Free-text dual-format extractor: requires the literal hyphen for id10 (so unbroken 10-char
# hex strings like `43badcab82` never false-match) and uses non-consuming Unicode word-character
# lookarounds so shared delimiters (`43bim-tox82, 10pev-diw99`), hyphen-delimited filenames, and
# `PLAN-43bim-tox82` handles match while adjacent ASCII/Unicode word chars (`43bim-tox820`,
# `43bim-tox82é`) are rejected. Explicit ASCII ranges in ARTIFACT_ID_PATTERN ensure only ASCII
# characters match inside the ID itself.
ARTIFACT_ID_WORD_RE = re.compile(rf"(?<!\w){ARTIFACT_ID_PATTERN}(?!\w)")


def is_valid_id6(token: str) -> bool:
    """True iff ``token`` is exactly a 6-char base36-lowercase id."""

    return isinstance(token, str) and bool(ID6_RE.match(token))


def is_valid_id10(token: str) -> bool:
    """True iff ``token`` is exactly a canonical ``MNCuVCu-CuVCuMN`` artifact id."""

    return isinstance(token, str) and bool(ID10_RE.match(token))


def is_valid_artifact_id(token: str) -> bool:
    """True iff ``token`` is a canonical ``id10`` or legacy ``id6`` artifact id."""

    return isinstance(token, str) and bool(ARTIFACT_ID_RE.match(token))


def normalize_artifact_id_lookup(raw: str) -> Optional[str]:
    """Normalize an explicit artifact ID lookup to its canonical lowercase form, or ``None``.

    Trims only ASCII space and horizontal tab (never newlines, carriage returns, or non-ASCII
    whitespace), requires pure ASCII, folds uppercase ASCII to lowercase, inserts ``-`` after
    index 5 only for 10-character compact spellings without hyphens (e.g. ``43BIMTOX82`` ->
    ``43bim-tox82``), and validates against :func:`is_valid_artifact_id`.
    """

    if not isinstance(raw, str):
        return None
    cleaned = raw.strip(" \t")
    if not cleaned or not cleaned.isascii():
        return None
    lowered = cleaned.lower()
    if len(lowered) == 10 and "-" not in lowered:
        candidate = f"{lowered[:5]}-{lowered[5:]}"
    else:
        candidate = lowered
    return candidate if is_valid_artifact_id(candidate) else None


def iter_id6_in_text(text: str) -> List[str]:
    """Return every ``\\b<id6>\\b`` word-boundary match in ``text`` (low-level; matches any 6-token)."""

    return ID6_WORD_RE.findall(text)


def iter_artifact_ids_in_text(text: str) -> List[str]:
    """Return every canonical ``id10`` (literal hyphen required) or ``id6`` match in ``text``.

    Matches ``ID10_PATTERN`` before ``ID6_PATTERN`` using non-consuming ``(?<!\\w)`` / ``(?!\\w)``
    lookarounds so shared delimiters are never consumed and adjacent ASCII or Unicode word
    characters prevent partial matches.
    """

    return ARTIFACT_ID_WORD_RE.findall(text)


def _draw_id6_candidate(rng: Callable[[str], str]) -> str:
    return "".join(rng(ID6_ALPHABET) for _ in range(ID6_LENGTH))


def _draw_id10_candidate(rng: Callable[[str], str]) -> str:
    return (
        rng(ID10_LEADING_DIGITS)
        + rng(ID10_DIGITS)
        + rng(ID10_CONSONANTS)
        + rng(ID10_VOWELS)
        + rng(ID10_CONSONANTS)
        + "-"
        + rng(ID10_CONSONANTS)
        + rng(ID10_VOWELS)
        + rng(ID10_CONSONANTS)
        + rng(ID10_LEADING_DIGITS)
        + rng(ID10_DIGITS)
    )


def generate_id6(
    existing: Iterable[str],
    _rng: Optional[Callable[[str], str]] = None,
    *,
    max_attempts: int = 10000,
) -> str:
    """Generate a fresh 6-char base36-lowercase id not in ``existing`` (collision-checked).

    DELIBERATELY PURE. It takes the collision set as an ARGUMENT and never fetches one itself, and
    ``_rng`` is injectable, which together are what make a forced-collision test possible (pin the
    rng to a candidate that is already taken and assert the generator moves past it). A version that
    reached out to the filesystem for its own set could not be unit-tested that way. Callers that
    want the repository-wide set ask :func:`global_id6s` for it and pass the result in.
    """

    if isinstance(max_attempts, bool) or max_attempts < 1:
        raise ValueError(f"max_attempts must be >= 1, got {max_attempts!r}")
    occupied = (
        existing
        if isinstance(existing, (set, frozenset))
        else set(existing)
        if existing
        else set()
    )
    rng = _rng or secrets.choice
    for _ in range(max_attempts):
        candidate = _draw_id6_candidate(rng)
        if candidate not in occupied:
            return candidate
    raise ArtifactIdAllocationError(
        f"could not generate a unique id6 after {max_attempts} attempts"
    )


def generate_id10(
    existing: Iterable[str],
    _rng: Optional[Callable[[str], str]] = None,
    *,
    max_attempts: int = 10000,
) -> str:
    """Generate a fresh lowercase canonical ``MNCuVCu-CuVCuMN`` id not in ``existing``.

    DELIBERATELY PURE. Draws uniformly from ``ID10_LEADING_DIGITS``, ``ID10_DIGITS``,
    ``ID10_CONSONANTS``, and ``ID10_VOWELS`` via ``_rng`` (defaulting to ``secrets.choice``),
    raising ``ValueError`` when ``max_attempts < 1`` and :class:`ArtifactIdAllocationError` when
    ``max_attempts`` is exhausted (spec ``76yeh-wib20`` R3.1, R3.4).
    """

    if isinstance(max_attempts, bool) or max_attempts < 1:
        raise ValueError(f"max_attempts must be >= 1, got {max_attempts!r}")
    occupied = (
        existing
        if isinstance(existing, (set, frozenset))
        else set(existing)
        if existing
        else set()
    )
    rng = _rng or secrets.choice
    for _ in range(max_attempts):
        candidate = _draw_id10_candidate(rng)
        if candidate not in occupied:
            return candidate
    raise ArtifactIdAllocationError(
        f"could not generate a unique id10 after {max_attempts} attempts"
    )


def global_id6s(repo_root) -> set:
    """Every id6 in use ANYWHERE in the repository's records: THE collision set for minting.

    WHY THIS EXISTS (IPD ``33tem-rom28`` E-01). id6 identity is repository-WIDE, but minting was
    per-TREE at all eleven call sites: ``backlog`` checked backlog ids, ``specs`` spec ids, and so
    on, so a fresh backlog id6 could equal an existing spec's and nothing would notice until after
    the file was written. This helper is the one set that makes that impossible, and every mint site
    passes it to :func:`generate_id6`.

    IT DELIBERATELY INCLUDES TERMINAL ARTIFACTS, which is the load-bearing detail. An executed plan's
    or a done item's id6 is permanently cited across the repository (``Item-Dependencies``,
    ``From-Backlog``, ``From-Spec``, review filenames, prose), so re-minting it is a real collision
    even though the original is no longer live. The measured motivating case is exactly this shape:
    ``59reh-rip26`` is held by a plan in ``executed/``.

    THE RETURNED SET IS A CONSERVATIVE SUPERSET, NOT AN EXACT CENSUS, AND THAT ASYMMETRY IS THE
    POINT (IPD ``33tem-rom28`` E-07). It is built from readers that are UNBOUNDED, i.e. they match a
    ``- Id:``/``id:`` line ANYWHERE in a document including inside a fenced code block, so a research
    report QUOTING another artifact's metadata block contributes that quoted id6 here. Measured: the
    set holds ``59reh-rip26`` partly because two research documents quote it as an example.

    * For MINTING that over-collection is HARMLESS and even conservative: refusing to mint one
      already-quoted candidate costs one draw out of 36**6, and the result is still guaranteed not to
      collide with anything real.
    * For CHECKING it is WRONG, because treating a quotation as a declaration manufactures a
      collision finding for a document whose real identity is its own. That is a live defect and it
      is NOT fixed here; bounding the identity readers to the front-matter region is owned by IPD
      ``66vip-yit47`` (from backlog ``71hig-qib87``).

    THE SPECIFIC UNBOUNDED READER BEHIND THIS SET IS ``artifact_adopt.scan_body_identities`` /
    ``_BULLET_ID_RE``, and it is deliberately left unbounded by plan ``80zic-med94`` because minting
    requires a conservative superset: refusing to mint an id6 that some document merely quotes costs
    one draw out of 36**6, while narrowing the collision set risks minting a genuine duplicate.
    The unbounded readers behind checking, status resolution, and dependency indexing were bounded
    to the metadata region by ``66vip-yit47`` and ``80zic-med94``. ``tests/test_id6_global_mint.py`` (restored in
    backlog ``46mek-puj71``, plan ``27bez-jux23``) asserts the superset behavior so this cannot be mistaken for
    an exact census.

    So do NOT "optimize" this onto a checker's reader, do not describe it to a user as "the id6s in
    use", and never reuse it to decide that a collision EXISTS. Over-collect for minting; parse
    precisely for checking.

    Falls back to a per-caller empty set only if the scan genuinely cannot run (no records tree),
    because a mint must not be blocked by an unreadable repository; the caller's own per-tree set is
    unioned in by :func:`mint_id6` so a fallback is never worse than the previous behavior.
    """

    try:
        from agent_workflows import artifact_adopt as _adopt

        return set(_adopt.repository_id6s(Path(repo_root)))
    except Exception:
        return set()


def global_artifact_ids(repo_root) -> set:
    """Repository-wide conservative superset of all canonical artifact IDs (``id10`` and ``id6``).

    Delegates to :func:`global_id6s` (backed by ``artifact_adopt.repository_id6s``), covering
    live, terminal, and archived records.
    """

    return global_id6s(repo_root)


def repo_root_of(path) -> Path:
    """Walk up from any path inside a repository to its root; fall back to the path itself.

    Exists so a caller holding only a TREE root (``research_cmd`` is handed a ``research_root``, not a
    repo root) can still reach the repository-wide mint set. Same marker set and shape as
    ``status_set._repo_root_of`` / ``specs._repo_root_of``.
    Routes through project_context.record_owner_root first to map records under AW_HOME to their owning repository (backlog 84xug-zov18).
    """

    p = Path(path).resolve()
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
    return p


def mint_id6(
    repo_root,
    existing: Optional[set] = None,
    _rng: Optional[Callable[[str], str]] = None,
) -> str:
    """Mint a fresh id6 collision-checked against the REPOSITORY-WIDE set (plus ``existing``).

    This is the seam every mint call site uses (IPD ``33tem-rom28`` E-01). ``existing`` is the caller's
    own per-tree set, UNIONED rather than replaced, for two reasons: a caller may hold ids that are
    not on disk yet (``research_cmd`` mints a whole Set in one pass and adds each id6 as it goes),
    and if the repository-wide scan degrades to empty the mint is still no worse than the per-tree
    check it replaced.

    :func:`generate_id6` stays pure; this function is the impure wrapper that fetches the set.
    """

    pool = global_id6s(repo_root)
    if existing:
        pool |= set(existing)
    return generate_id6(pool, _rng)


# --------------------------------------------------------------------------------------
# Cross-worktree lock-guarded artifact ID allocation (spec 76yeh-wib20 R3, R4.2; IPD 77wuy-hek50)
# --------------------------------------------------------------------------------------


@contextlib.contextmanager
def artifact_allocation_lock(
    repo_root: os.PathLike[str] | str,
    *,
    timeout: float = 5.0,
) -> Iterator[Any]:
    """Acquire the repository-scoped cross-worktree artifact ID allocation lock.

    Resolves the lock under the shared checkout control root
    (``<control_root>/state/runtime/locks/artifact_id_alloc.lock``) so linked Git worktrees of the
    same checkout coordinate on one lock file. Polls non-blocking ``platform_lock.acquire`` (never
    ``blocking=True``) with a bounded sleep up to ``timeout`` seconds, raising
    :class:`ArtifactIdAllocationError` on timeout and releasing the handle in ``finally``.

    NOTE: ``platform_lock`` is deliberately NON-RE-ENTRANT. Callers that already hold
    :func:`artifact_allocation_lock` MUST NOT re-enter it on the same thread/process; pass
    ``hold_lock=False`` to :func:`allocate_artifact_id` instead.
    """

    if isinstance(timeout, bool) or timeout < 0:
        raise ValueError(f"timeout must be >= 0, got {timeout!r}")

    from agent_workflows import ipd_lifecycle as _ipd_lifecycle
    from agent_workflows import platform_lock as _platform_lock

    home_root = _ipd_lifecycle.home_state_project_root(Path(repo_root))
    control_root = (
        home_root
        if home_root is not None
        else _ipd_lifecycle.checkout_control_root(Path(repo_root))
    )
    lock_path = control_root / "state" / "runtime" / "locks" / "artifact_id_alloc.lock"
    lock_path.parent.mkdir(parents=True, exist_ok=True)

    deadline = time.monotonic() + float(timeout)
    poll_interval = 0.01
    while True:
        try:
            handle = _platform_lock.acquire(lock_path)
            break
        except _platform_lock.LockBusy as exc:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise ArtifactIdAllocationError(
                    f"timed out after {timeout:.2f}s waiting for artifact allocation lock "
                    f"{lock_path}"
                ) from exc
            time.sleep(min(poll_interval, remaining))
            poll_interval = min(poll_interval * 1.5, 0.05)

    try:
        yield handle
    finally:
        handle.release()


def _linked_worktree_roots(repo_root: Path) -> List[Path]:
    """Return ``repo_root`` plus every existing linked Git worktree root."""

    root = Path(repo_root)
    roots: List[Path] = []
    seen: Set[str] = set()

    def _add(p: Path) -> None:
        try:
            key = str(p.resolve())
        except OSError:
            key = str(p)
        if key not in seen:
            seen.add(key)
            roots.append(p)

    _add(root)
    try:
        env = dict(os.environ)
        env["GIT_OPTIONAL_LOCKS"] = "0"
        proc = subprocess.run(
            ["git", "-C", str(root), "worktree", "list", "--porcelain"],
            capture_output=True,
            text=True,
            env=env,
            timeout=10,
        )
        if proc.returncode == 0:
            for line in proc.stdout.splitlines():
                if line.startswith("worktree "):
                    wt_str = line[len("worktree ") :].strip()
                    if wt_str:
                        wt_path = Path(wt_str)
                        if wt_path.is_dir():
                            _add(wt_path)
    except (OSError, subprocess.SubprocessError):
        pass
    return roots


def _scan_meta_dir_ids(meta_dir: Path, out: Set[str]) -> None:
    """Collect valid canonical artifact IDs from ``meta/*.jsonl`` stems directly on disk."""

    try:
        with os.scandir(meta_dir) as entries:
            for entry in entries:
                name = entry.name
                if name.endswith(".jsonl") and entry.is_file():
                    stem = name[:-6]
                    if is_valid_artifact_id(stem):
                        out.add(stem)
    except OSError:
        pass


def _occupied_artifact_ids(
    repo_root: os.PathLike[str] | str,
    existing: Optional[Iterable[str]] = None,
) -> Set[str]:
    """Union occupied artifact IDs across linked worktrees, direct ``meta/*.jsonl`` scans, and ``existing``.

    Scanning ``meta/*.jsonl`` directly via ``os.scandir`` ensures a stale ``index.db`` read by
    ``artifact_adopt.repository_id6s`` cannot hide an uncommitted creation from a sibling worktree.
    """

    from agent_workflows.project_context import project_records_dir

    root = Path(repo_root)
    occupied: Set[str] = set()
    scanned_meta_dirs: Set[str] = set()

    for wt in _linked_worktree_roots(root):
        occupied |= global_artifact_ids(wt)
        meta_candidates: List[Path] = []
        try:
            meta_candidates.append(Path(project_records_dir(wt)) / "meta")
        except Exception:
            pass
        meta_candidates.append(wt / ".aw" / "records" / "meta")
        for meta_dir in meta_candidates:
            try:
                mkey = str(meta_dir.resolve())
            except OSError:
                mkey = str(meta_dir)
            if mkey in scanned_meta_dirs:
                continue
            scanned_meta_dirs.add(mkey)
            _scan_meta_dir_ids(meta_dir, occupied)

    if existing is not None:
        for item in existing:
            if isinstance(item, str) and item:
                occupied.add(item)
    return occupied


def _resolve_issuance_mode(
    repo_root: os.PathLike[str] | str, mode: Optional[str]
) -> str:
    from agent_workflows import config as _config

    if mode is None:
        return _config.get_artifact_id_issuance_mode(repo_root)
    if not isinstance(mode, str) or mode not in _config.ARTIFACT_ID_ISSUANCE_MODES:
        raise ValueError(
            f"invalid artifact ID issuance mode {mode!r}; "
            f"expected one of {_config.ARTIFACT_ID_ISSUANCE_MODES!r}"
        )
    return mode


def allocate_artifact_id(
    repo_root: os.PathLike[str] | str,
    *,
    mode: Optional[str] = None,
    existing: Optional[Iterable[str]] = None,
    _rng: Optional[Callable[[str], str]] = None,
    max_attempts: int = 10000,
    timeout: float = 5.0,
    hold_lock: bool = True,
) -> str:
    """Allocate a fresh canonical artifact ID for ``repo_root`` in ``mode`` (or configured policy).

    Resolves ``mode`` from ``config.get_artifact_id_issuance_mode(repo_root)`` when ``None`` and
    rejects invalid explicit ``mode`` values with ``ValueError``. When ``hold_lock=True``, holds
    :func:`artifact_allocation_lock` around occupancy scanning and candidate generation; pass
    ``hold_lock=False`` when the caller already holds :func:`artifact_allocation_lock` (because
    ``platform_lock`` is non-re-entrant) or during lock-free dry-run previews.
    """

    if isinstance(max_attempts, bool) or max_attempts < 1:
        raise ValueError(f"max_attempts must be >= 1, got {max_attempts!r}")
    if isinstance(timeout, bool) or timeout < 0:
        raise ValueError(f"timeout must be >= 0, got {timeout!r}")
    effective_mode = _resolve_issuance_mode(repo_root, mode)

    def _draw() -> str:
        pool = _occupied_artifact_ids(repo_root, existing=existing)
        if effective_mode == "id10":
            return generate_id10(pool, _rng=_rng, max_attempts=max_attempts)
        return generate_id6(pool, _rng=_rng, max_attempts=max_attempts)

    if hold_lock:
        with artifact_allocation_lock(repo_root, timeout=timeout):
            return _draw()
    return _draw()


def allocate_and_create(
    repo_root: os.PathLike[str] | str,
    create_fn: Callable[[str], Any],
    *,
    mode: Optional[str] = None,
    existing: Optional[Iterable[str]] = None,
    _rng: Optional[Callable[[str], str]] = None,
    max_attempts: int = 10000,
    timeout: float = 5.0,
    dry_run: bool = False,
) -> Tuple[str, Any]:
    """Allocate an artifact ID and run ``create_fn(candidate_id)`` under one cross-worktree lock.

    When ``dry_run=True``, does NOT acquire :func:`artifact_allocation_lock` (writing zero lock
    files on disk) and does NOT invoke ``create_fn``, returning
    ``(allocate_artifact_id(..., hold_lock=False), None)``.

    When ``dry_run=False``, holds :func:`artifact_allocation_lock` across both
    :func:`_occupied_artifact_ids` scanning and ``create_fn(candidate_id)``, retrying within the
    remaining ``max_attempts`` budget only on genuine ID-collision errors (``FileExistsError`` or
    ``ValueError`` containing ``"optimistic concurrency failure"`` from
    ``artifact_meta.create(..., expect_seq=0)``). Non-collision exceptions propagate immediately.
    Raises :class:`ArtifactIdAllocationError` without mutating existing records if retries are
    exhausted.
    """

    if isinstance(max_attempts, bool) or max_attempts < 1:
        raise ValueError(f"max_attempts must be >= 1, got {max_attempts!r}")
    if isinstance(timeout, bool) or timeout < 0:
        raise ValueError(f"timeout must be >= 0, got {timeout!r}")
    effective_mode = _resolve_issuance_mode(repo_root, mode)

    if dry_run:
        candidate = allocate_artifact_id(
            repo_root,
            mode=effective_mode,
            existing=existing,
            _rng=_rng,
            max_attempts=max_attempts,
            timeout=timeout,
            hold_lock=False,
        )
        return candidate, None

    rng = _rng or secrets.choice
    draw = _draw_id10_candidate if effective_mode == "id10" else _draw_id6_candidate

    with artifact_allocation_lock(repo_root, timeout=timeout):
        occupied = _occupied_artifact_ids(repo_root, existing=existing)
        last_collision: Optional[Exception] = None
        for _ in range(max_attempts):
            candidate = draw(rng)
            if candidate in occupied:
                continue
            occupied.add(candidate)
            try:
                result = create_fn(candidate)
            except FileExistsError as exc:
                last_collision = exc
                continue
            except ValueError as exc:
                if "optimistic concurrency failure" in str(exc).lower():
                    last_collision = exc
                    continue
                raise
            return candidate, result

        detail = (
            f" (last collision: {last_collision})" if last_collision is not None else ""
        )
        raise ArtifactIdAllocationError(
            f"could not allocate and create a unique {effective_mode} artifact "
            f"after {max_attempts} attempts{detail}"
        )


# --------------------------------------------------------------------------------------
# Slug / set-id kebab normalization
# --------------------------------------------------------------------------------------

_KEBAB_STRIP_RE = re.compile(r"[^a-z0-9]+")


def kebab(text: str) -> str:
    """Lowercase kebab-case a free string; collapse separators."""

    return _KEBAB_STRIP_RE.sub("-", text.strip().lower()).strip("-")


def kebab_slug(text: str, max_len: int, default: str) -> str:
    """The ONE slug builder for record filenames: kebab-case ``text``, cut to ``max_len`` characters,
    and never start or end with a hyphen (the filename grammar rejects that; maintainer ruling
    2026-11-09). Returns ``default`` when nothing is left. Cutting first and stripping after is the
    point: a cut can land on a separator, which is how 8 tracked backlog names gained a trailing
    hyphen before this existed."""

    return kebab(text or "")[:max_len].strip("-") or default


# --------------------------------------------------------------------------------------
# Monthly-shard date math (YYYYMM)
# --------------------------------------------------------------------------------------

SHARD_DIR_RE = re.compile(r"\A(?P<yyyymm>\d{6})\Z")
_LEGACY_WEEKLY_SHARD_RE = re.compile(r"\A\d{6}-W\d{2}\Z")


def shard_dirname(yyyymm: str, week: int = 0) -> str:
    """Return a monthly shard directory name ``YYYYMM`` (e.g. ``202607``)."""

    cleaned = yyyymm.replace("-", "").strip()
    return cleaned[:6]


def is_valid_shard_dirname(name: str) -> bool:
    """True iff ``name`` is a valid monthly shard directory name ``YYYYMM`` (or legacy weekly)."""

    return bool(SHARD_DIR_RE.match(name) or _LEGACY_WEEKLY_SHARD_RE.match(name))


def shard_for_date(yyyymmdd: str) -> str:
    """Map a ``YYYYMMDD`` date to its monthly shard name ``YYYYMM``.

    Deterministic, dependency-free, and aligns with the project's ``YYYYMMDD`` naming grammar.
    """

    cleaned = yyyymmdd.replace("-", "").strip()
    return cleaned[:6]


# --------------------------------------------------------------------------------------
# Workflow history UTC date helper (spec 45xew-rij49 Section 4.2b; IPD 34sip-fob64 E-01)
# --------------------------------------------------------------------------------------


def utc_history_date() -> str:
    """Return the current date in UTC as ``YYYY-MM-DD`` for artifact workflow history records.

    Authority: Spec ``45xew-rij49`` Section 4.2b ("One clock for each stored value") requires all history
    writers to record UTC dates; local time is a render-time concern only.

    DO NOT CALL THIS FOR FILENAME DATES. Artifact filename date prefixes (e.g. ``YYYYMMDD-...``)
    are governed by ``DECISIONS.md`` D55 ("Human-facing timestamps use LOCAL time, not UTC")
    and MUST remain machine-local.
    """
    return datetime.datetime.now(datetime.timezone.utc).date().strftime("%Y-%m-%d")


# --------------------------------------------------------------------------------------
# Technical writing standard pointer (spec 26suj-qic41 R-06; IPD 15xad-qos36 E-01)
# --------------------------------------------------------------------------------------


def writing_standard_pointer(noun: str) -> str:
    """Return the pointer line directing authors to the technical writing standard."""
    return (
        f"> Write and proofread this {noun} per the technical writing standard, "
        "`.aw/system/workflows/technical-writing/technical-writing.md` "
        "(`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), "
        "including requirement 12 (diagrams)."
    )


# --------------------------------------------------------------------------------------
# The ONE lifecycle-commit subject grammar (IPD `15gog-puf24` E-02)
# --------------------------------------------------------------------------------------
#
# WHO ELSE READS THIS, and why it must be one definition rather than four literals.
# `aw ipd finalize` WRITES this subject (`ipd_lifecycle.finalize_plan`, the `commit_msg` it composes),
# the local pre-commit gate MATCHES it to authorize an in-tree executed-transition during a merge
# (`hooks/executed_transition_gate._intree_finalize_evidence_ok`), the finalize transaction's own
# outcome classifier PREFIX-matches it to recognize its own commit
# (`ipd_lifecycle._lifecycle_commit_exists`), and the run viewer's discrepancy classifier reads it out
# of history as evidence that a forward lifecycle move really happened
# (`artifact_audit.build_finalize_evidence_index`).
#
# THE FAILURE THIS PREVENTS IS SILENT AND ONE-SIDED. A fourth hand-written literal drifts from the
# producer the first time the subject changes, and the way it drifts is not a crash: the GATE stops
# recognizing genuine finalizes (so `--no-verify` becomes routine again) or the VIEWER stops finding
# real evidence (so every legitimately finalized row degrades to `unknown`). Neither shows up as a test
# failure in the module that changed. Change the subject HERE and every reader moves with it.
#
# Stdlib-only and dependency-free on purpose: the pre-commit gate deliberately keeps its module
# imports to `subprocess`/`pathlib`/`typing` and imports `ipd_lifecycle` lazily, so the constant
# cannot live in the producer without making the gate import-heavy.

#: The literal marker word every lifecycle commit subject carries before its verb.
LIFECYCLE_SUBJECT_KEYWORD = "lifecycle"


def lifecycle_commit_prefix(plan_id: str) -> str:
    """``lifecycle(<plan_id>)`` - the plan-bound prefix every lifecycle commit subject starts with.

    PLAN-BOUND BY CONSTRUCTION, which is a security property and not formatting: a finalize commit for
    plan A must never authorize or evidence a transition for plan B, so every reader binds on the id6
    inside the parentheses rather than on the keyword alone.
    """
    return f"{LIFECYCLE_SUBJECT_KEYWORD}({plan_id})"


def finalize_commit_subject(plan_id: str) -> str:
    """``lifecycle(<plan_id>): finalize`` - the EXACT subject form `aw ipd finalize` writes.

    Readers match a subject that STARTS WITH this string (the producer appends
    ``<id6> -> executed``). Deliberately narrow: a looser match would let an ordinary work commit that
    merely names the plan pass as finalize evidence, which is the hand-edit bypass wearing a different
    hat (`executed_transition_gate` OQ-02).
    """
    return f"{lifecycle_commit_prefix(plan_id)}: finalize"


# --------------------------------------------------------------------------------------
# Writing-command safety helpers (atomic write, tracked git mv)
# --------------------------------------------------------------------------------------


# The verbatim-preserved trees, named as consecutive path segments so a relative and an absolute
# path both match. `.pre-commit-config.yaml` deliberately excludes these from every content-MUTATING
# hook because "their own formatting/punctuation is intentional": an externally authored research
# artifact is cited as delivered. This writer must therefore not become the second mutator that
# exclusion exists to prevent, even though it (unlike the hooks) really does rewrite those files
# (`aw research set-outcome`/`set-priority`, `research_archive`, and the shared reference rewriter all
# write through here).
_VERBATIM_PRESERVED_SEGMENTS = (
    (".aw", "records", "research"),
    (".aw", "records", "docs", "research"),
    ("records", "research"),
    ("records", "docs", "research"),
    (".agents", "docs", "research"),
)


def _is_verbatim_preserved(path: Path) -> bool:
    """True iff ``path`` lies in a tree whose delivered formatting must not be rewritten."""

    parts = path.parts
    for segments in _VERBATIM_PRESERVED_SEGMENTS:
        span = len(segments)
        for i in range(len(parts) - span + 1):
            if parts[i : i + span] == segments:
                return True
    return False


def normalize_artifact_markdown(text: str) -> str:
    """Strip per-line trailing whitespace and end with exactly one newline.

    WHY AT THE WRITER RATHER THAN LEFT TO THE HOOK. Four of this repository's pre-commit hooks
    (``trailing-whitespace``, ``end-of-file-fixer``, ``ruff --fix``, ``ruff-format``) FIX a staged file
    and then REJECT the commit, and their exclude regex does not cover the ``.aw/records`` trees where
    agents write most. So one stray trailing space cost a full commit round trip. ``commit_isolated``
    now recovers from that in a single retry; this removes the trigger instead, which is strictly
    better because no retry is cheaper than one.

    THE RENDERERS DO NOT ALREADY DO THIS, measured rather than assumed: the record renderers
    ``rstrip()`` the WHOLE FILE, which leaves per-line trailing whitespace untouched (a
    rendered body containing ``'body line with trailing   '`` kept that line verbatim).

    THE MARKDOWN HARD-LINE-BREAK TRADEOFF IS DELIBERATE AND OWNED HERE. A per-line rstrip destroys
    markdown's two-space hard line break. That is NOT a new loss: the ``trailing-whitespace`` hook
    ALREADY destroys it on every non-excluded path, so this makes the writer AGREE with the hook rather
    than fight it, and the alternative (writing a break the hook will delete at commit time) is the
    churn this change exists to end. MEASURED BASIS, so the claim is evidence and not recollection: at
    HEAD ``4b68a786`` there are ZERO two-space hard breaks and ZERO trailing-whitespace lines across
    the 1304 tracked ``.aw/records`` markdown files, so nothing in the corpus relies on the break and
    there is no backlog of dirty files to migrate. This is preventive, not remedial. Use an explicit
    ``<br>`` (or a blank line) where a hard break is genuinely wanted.
    """

    normalized = "\n".join(line.rstrip() for line in text.split("\n")).rstrip("\n")
    # An EMPTY result stays empty rather than becoming a lone newline: `end-of-file-fixer` treats an
    # all-whitespace file as empty, and inventing a newline here would hand the hook something to fix.
    return f"{normalized}\n" if normalized else ""


def current_umask() -> int:
    """Read the process umask without leaving it changed.

    On Linux, reads the ``Umask:`` field from ``/proc/self/status`` when present to avoid mutating
    process state in a multi-threaded runner. Falls back to the portable ``os.umask`` set-and-restore
    idiom when ``/proc`` is unavailable or does not report a umask.
    """
    try:
        with open("/proc/self/status", "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith("Umask:"):
                    return int(line.split(":", 1)[1].strip(), 8)
    except (OSError, ValueError):
        pass

    current = os.umask(0o022)
    os.umask(current)
    return current


def replacement_mode(path: Path | str) -> int:
    """Return the mode to give a newly written or replaced file.

    When ``path`` exists, preserve its existing permission mode (``stat.S_IMODE``) so an in-place
    rewrite respects deliberate permission changes (e.g. ``chmod 640`` or sealed files).
    When ``path`` does not exist, compute the standard file creation mode ``0o666 & ~current_umask()``.
    """
    try:
        st = os.stat(path)
        return stat.S_IMODE(st.st_mode)
    except OSError:
        return 0o666 & ~current_umask()


def atomic_write(
    path: Path, text: str, *, prefix: str = ".aw-tmp-", verbatim: bool = False
) -> None:
    """Write-to-temp-then-rename so an interrupted apply never leaves a partial file.

    ARTIFACT MARKDOWN IS NORMALIZED ON THE WAY OUT (per-line trailing whitespace stripped, exactly one
    final newline) via :func:`normalize_artifact_markdown`, so a tool-authored artifact never gives the
    mutating pre-commit hooks anything to fix. THREE EXEMPTIONS, all load-bearing:

    * A NON-MARKDOWN write is passed through BYTE-FOR-BYTE. This helper is not markdown-only: the
      leak-sanitizer allowlist/user-hints and OpenCode's ``opencode.json`` are written through this
      shape too, and reformatting JSON or config is not this normalizer's business (a
      whitespace-significant value would be altered). The gate is the destination suffix, which this
      function already knows from ``path``.
    * A write into a VERBATIM-PRESERVED research tree is passed through byte-for-byte, on the basis of
      the pre-commit config's own stated reason for excluding those trees from every mutating hook.
      See :data:`_VERBATIM_PRESERVED_SEGMENTS`.
    * An explicit opt-in ``verbatim=True`` write skips :func:`normalize_artifact_markdown` even for a
      ``.md`` file outside :data:`_VERBATIM_PRESERVED_SEGMENTS` (used by ``aw adopt`` to preserve
      dropped prompt bytes without changing global pre-commit exclusions).
    """

    if (
        not verbatim
        and path.suffix.lower() == ".md"
        and not _is_verbatim_preserved(path)
    ):
        text = normalize_artifact_markdown(text)

    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=prefix, suffix=".md")
    try:
        # newline="\n": never translate to CRLF on Windows; the written bytes are the text's bytes.
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        os.chmod(tmp, replacement_mode(path))
        os.replace(tmp, str(path))
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


class MoveOutsideRepositoryError(ValueError):
    """Raised when a move crosses the repository boundary or targets the repository root."""


def git_mv(repo_root: Path, src_rel: str, dst_rel: str) -> None:
    """git mv (staged, not committed), with a filesystem fallback for untracked files.

    Enforces repository containment: refuses moves that cross the repository boundary
    (source inside and destination outside, or source outside and destination inside,
    or destination resolving to the repository root itself). Moves where both source
    and destination resolve outside the repository are permitted without raising,
    supporting out-of-tree record backends (companion or home records).
    """
    resolved_root = Path(repo_root).resolve()
    resolved_src = (resolved_root / src_rel).resolve()
    resolved_dst = (resolved_root / dst_rel).resolve()

    def _is_strictly_inside(p: Path, root: Path) -> bool:
        try:
            p.relative_to(root)
            return p != root
        except ValueError:
            return False

    src_inside = _is_strictly_inside(resolved_src, resolved_root)
    dst_inside = _is_strictly_inside(resolved_dst, resolved_root)

    if resolved_dst == resolved_root:
        raise MoveOutsideRepositoryError(
            f"destination resolves to repository root itself: "
            f"src={src_rel} ({resolved_src}), dst={dst_rel} ({resolved_dst}), root={repo_root} ({resolved_root})"
        )

    if src_inside != dst_inside:
        raise MoveOutsideRepositoryError(
            f"boundary-crossing move refused: src={src_rel} ({resolved_src}, inside={src_inside}), "
            f"dst={dst_rel} ({resolved_dst}, inside={dst_inside}), root={repo_root} ({resolved_root})"
        )

    use_git = True
    actual_git_root = resolved_root
    actual_src_arg = src_rel
    actual_dst_arg = dst_rel

    if not src_inside and not dst_inside:
        try:
            from agent_workflows import project_context

            owner = project_context.record_owner_root(resolved_src) or resolved_root
            ctx = project_context.resolve_project_context(target_repo=str(owner))
            if ctx.records_backend in (
                project_context.RecordsBackend.COMPANION.value,
                project_context.RecordsBackend.HOME.value,
            ):
                records_root = Path(ctx.logical_roots["records"]).resolve()
                gr = project_context.record_git_root(resolved_src)
                if gr is not None:
                    gr_res = gr.resolve()
                    if not _is_strictly_inside(resolved_dst, gr_res):
                        raise MoveOutsideRepositoryError(
                            f"external records move escapes git repository {gr_res}: "
                            f"src={src_rel} ({resolved_src}), dst={dst_rel} ({resolved_dst})"
                        )
                    actual_git_root = gr_res
                    actual_src_arg = str(resolved_src.relative_to(actual_git_root))
                    actual_dst_arg = str(resolved_dst.relative_to(actual_git_root))
                else:
                    use_git = False
                    if _is_strictly_inside(
                        resolved_src, records_root
                    ) and not _is_strictly_inside(resolved_dst, records_root):
                        raise MoveOutsideRepositoryError(
                            f"external records move escapes records root {records_root}: "
                            f"src={src_rel} ({resolved_src}), dst={dst_rel} ({resolved_dst})"
                        )
        except MoveOutsideRepositoryError:
            raise
        except Exception:
            pass

    resolved_dst.parent.mkdir(parents=True, exist_ok=True)
    if use_git:
        result = subprocess.run(
            [
                "git",
                "-C",
                str(actual_git_root),
                "mv",
                "--",
                str(actual_src_arg),
                str(actual_dst_arg),
            ],
            capture_output=True,
            text=True,
        )
        if result.returncode == 0:
            return
    import shutil

    shutil.move(str(resolved_src), str(resolved_dst))


# --------------------------------------------------------------------------------------
# Repository-relative POSIX path rendering (IPD 44sub-qek13)
# --------------------------------------------------------------------------------------

RECORDS_SEGMENTS = (".aw/records/", ".agents/")
_RECORDS_SEGMENTS = RECORDS_SEGMENTS


def repo_relative_posix(
    path: Path | str, repo_root: Optional[Path | str] = None
) -> str:
    """Render ONE path as repo-relative POSIX text with a leak-free fallback.

    Policy, applied in order:
    (1) an empty value (empty str) or a '<...>' sentinel (such as '<repo>') is returned unchanged;
    (2) when `repo_root` is given, join a relative path onto the root and LEXICALLY normalize it
        (`os.path.normpath`, which collapses './' and '..' without touching the disk); return the
        relative POSIX string if that is inside the root's lexical spelling OR inside the RESOLVED
        root; else resolve ONLY THE PARENT directory (keeping the final component as spelled) and
        retry against the resolved root. Never resolve the final path component: resolving it
        renders an in-root symlinked FILE as its target (or, when the target is outside the root,
        as a bare name), which changes in-root output (F-10). Existence of the file is not required
        (as `_finding_rel_path`'s docstring requires, since `check_scope_path_target_stale` reasons
        about vanished paths);
    (3) otherwise, if the POSIX text contains a records segment ('.aw/records/' or '.agents/',
        defined once in :data:`RECORDS_SEGMENTS`), return the text from that segment on;
    (4) otherwise, if the path is absolute, or is relative but escaped the root in step 2,
        return the bare file name;
    (5) otherwise return the path's POSIX text unchanged.

    Accepts `str` or `Path`; step 1 tests the `str` form, so `Path("")` (whose text is '.')
    still flows through and returns '.' exactly as `specs.drift_location` does today.
    Catches `ValueError`, `OSError` and `RuntimeError` around the resolution and falls through
    to steps 3-5.

    The fallback to the bare file name (never an absolute path) complies with
    `docs/cli-output-contract.md` ("Path Sanitization and Leak Posture"), which forbids
    absolute machine-local paths on every output surface. With `repo_root=None`, this function
    is pure and cwd-independent (the `specs.drift_location` contract).
    """
    if isinstance(path, str):
        if not path or (path.startswith("<") and path.endswith(">")):
            return path
    elif str(path).startswith("<") and str(path).endswith(">"):
        return str(path)

    if repo_root is not None:
        p_str = str(path)
        r_str = str(repo_root)
        sep = os.sep
        if (
            not os.path.isabs(p_str)
            and r_str in (".", "")
            and p_str
            and p_str != "."
            and not p_str.startswith((".", "/", "\\"))
            and "//" not in p_str
            and "/./" not in p_str
            and "/../" not in p_str
            and not p_str.endswith(("/.", "/.."))
            and (
                sep == "/"
                or (
                    "\\\\" not in p_str
                    and "\\.\\" not in p_str
                    and "\\..\\" not in p_str
                    and not p_str.endswith(("\\.", "\\.."))
                )
            )
        ):
            rel = p_str.rstrip(sep) if p_str.endswith(sep) else p_str
            if rel:
                return rel.replace("\\", "/") if sep != "/" else rel
            return "."
        if (
            not os.path.isabs(p_str)
            and r_str in (".", "")
            and p_str.startswith((".aw/", ".agents/"))
            and "//" not in p_str
            and "/./" not in p_str
            and "/../" not in p_str
            and not p_str.endswith(("/.", "/.."))
            and "\\" not in p_str
        ):
            return p_str.rstrip("/")
        if os.path.isabs(p_str) and os.path.isabs(r_str):
            r_clean = r_str.rstrip(sep) or sep if len(r_str) > 1 else r_str
            if p_str == r_clean:
                return "."
            prefix = r_clean if r_clean == sep else r_clean + sep
            if (
                p_str.startswith(prefix)
                and "//" not in p_str
                and "/./" not in p_str
                and "/../" not in p_str
                and not p_str.endswith(("/.", "/.."))
                and (
                    sep == "/"
                    or (
                        "\\\\" not in p_str
                        and "\\.\\" not in p_str
                        and "\\..\\" not in p_str
                        and not p_str.endswith(("\\.", "\\.."))
                    )
                )
            ):
                rel = p_str[len(prefix) :]
                if rel.endswith(sep):
                    rel = rel.rstrip(sep)
                if rel:
                    return rel.replace("\\", "/") if sep != "/" else rel
                return "."

    p = Path(path)
    escaped_root = False

    if repo_root is not None:
        r = Path(repo_root)
        is_rel = not p.is_absolute()
        if is_rel:
            lexical_str = os.path.normpath(os.path.join(str(r), str(p)))
        else:
            lexical_str = os.path.normpath(str(p))
        lexical_p = Path(lexical_str)

        try:
            return lexical_p.relative_to(r).as_posix()
        except ValueError:
            pass

        try:
            resolved_root = _resolved_root(r)
            try:
                return lexical_p.relative_to(resolved_root).as_posix()
            except ValueError:
                pass

            try:
                parent = lexical_p.parent
                name = lexical_p.name
                resolved_parent = parent.resolve()
                candidate = resolved_parent / name
                return candidate.relative_to(resolved_root).as_posix()
            except ValueError:
                pass
        except (ValueError, OSError, RuntimeError):
            pass

        if lexical_p.is_absolute():
            try:
                from agent_workflows.project_context import project_records_dir

                rec_root = project_records_dir(r)
                if rec_root.is_absolute():
                    try:
                        rel_to_rec = lexical_p.relative_to(rec_root)
                        return (".aw/records" / rel_to_rec).as_posix()
                    except ValueError:
                        try:
                            resolved_rec = rec_root.resolve()
                            rel_to_rec = lexical_p.resolve().relative_to(resolved_rec)
                            return (".aw/records" / rel_to_rec).as_posix()
                        except (ValueError, OSError, RuntimeError):
                            pass
            except Exception:
                pass

        if is_rel:
            escaped_root = True

    posix = p.as_posix()
    for seg in RECORDS_SEGMENTS:
        idx = posix.find(seg)
        if idx != -1:
            return posix[idx:]

    if p.is_absolute() or escaped_root:
        return p.name

    return posix


# --------------------------------------------------------------------------------------
# Tracked-text scan root (the places that cite artifacts)
# --------------------------------------------------------------------------------------

# The pinned tracked-text scan roots, relative POSIX to the repo root. This is the single
# enumeration shared by the reference tools and the dangling detector across areas.
# `TODO.md` is DELIBERATELY ABSENT (durablecapture-03, `54nir-rav74`). It used to be listed, but no
# `TreePolicy` root covers a repository-root file, so `attention._classify_tree("TODO.md")` returned
# None and `attention.scan` dropped it with NO drift violation (the unclassified branch fires only
# under `.agents/`). That made it read-but-ignored: work written there vanished silently. The
# controlling spec authorizes retiring it (`.aw/records/specs/20260813-1833-01-attention-visible-
# backlog-tier.spec.md` G5: `TODO.md` "is then either retired or reduced to a pointer at the backlog
# tree + the Notes section"). Committed lightweight work belongs in `records/backlog/`, which IS
# scanned and IS attention-visible. Do not re-add `TODO.md` here: former invariant
# `tests/test_artifact_core.py::ScanRootClassificationInvariantTests` was deleted in `19313eed`;
# restored as `tests/test_scan_root_classification.py::ScanRootClassificationTests`.
SCAN_ROOTS = (
    "DECISIONS.md",
    "README.md",
    "ARCHITECTURE.md",
    ".agents/plans",
    ".agents/docs",
    ".agents/backlog",
    ".aw/records/plans",
    # Docs types flattened out of docs/ in Order 07 (spec 20260817-35goj-giy58-01); scan them directly.
    ".aw/records/specs",
    ".aw/records/research",
    ".aw/records/walkthroughs",
    ".aw/records/roadmaps",
    ".aw/records/prompt-library",
    ".aw/records/backlog",
    # Releases (ship-gate anchors). `releases` is a TRACKED tree in `attention_contract.TREE_POLICY`
    # and carries a full status map, but it matched NO scan root until durablecapture-02 (`23nez-zab52`),
    # so every release record was invisible to `aw attention` while the view still reported
    # `valid: true` (an unclassified file is only flagged as drift under `.agents/`). BOTH path
    # generations are listed, as for plans/backlog, but they are NOT interchangeable:
    # `.aw/records/releases` is the LOAD-BEARING entry, because `releases._releases_dir` writes and
    # reads there; `.agents/releases` (the `TreePolicy` root spelling) is carried for symmetry and
    # for pre-migration repositories, and on its own it fixes NOTHING here.
    ".agents/releases",
    ".aw/records/releases",
    # Prompts (staging tree; plan `68cub-siw37`). Tracked in attention_contract.TREE_POLICY with both
    # path generations for modern .aw/records/prompts and legacy .agents/prompts.
    ".agents/prompts",
    ".aw/records/prompts",
)

REFERENCE_SCAN_ROOTS = SCAN_ROOTS + (".aw/records/reviews", "tests")

_TEXT_SUFFIXES = (".md", ".txt")
_REFERENCE_TEXT_SUFFIXES = _TEXT_SUFFIXES + (".py",)

DEFAULT_IGNORED_DIR_NAMES = frozenset(
    {
        "tmp",
        ".tmp",
        ".git",
        "__pycache__",
        ".pytest_cache",
        ".ruff_cache",
        "node_modules",
        ".venv",
        "venv",
        ".aw/records/runs",
        ".aw/state",
        ".aw/workflow-artifacts",
        ".agent-workflows-installer-backups",
    }
)


@functools.lru_cache(maxsize=64)
def _resolved_root_str(root: str) -> str:
    """Memoized `Path(root).resolve()` as a string, keyed on the raw path.

    Safe to cache: a repo root's canonical location does not change within a process, and the
    key is the literal argument, so a different root gets a different entry. Only the RESOLUTION
    is cached, never any decision derived from it.
    """
    return Path(root).resolve().as_posix()


@functools.lru_cache(maxsize=64)
def _is_repository_untracked_backend(repo_root_str: str) -> bool:
    from agent_workflows.project_context import read_project_identity
    from agent_workflows.project_schema import RecordsBackend

    identity = read_project_identity(Path(repo_root_str))
    return identity.get("records_backend") == RecordsBackend.REPOSITORY_UNTRACKED.value


_MISSING_STAT: Tuple[int, int, int] = (-1, -1, -1)


def _stat_token(path: Path) -> Tuple[int, int, int]:
    """Return ``(st_mtime_ns, st_size, st_ino)`` for a regular file, or ``(-1, -1, -1)``."""
    try:
        st = path.stat()
    except OSError:
        return _MISSING_STAT
    if not stat.S_ISREG(st.st_mode):
        return _MISSING_STAT
    return (st.st_mtime_ns, st.st_size, st.st_ino)


def _find_git_root(path: Path) -> Path:
    """Walk ``(path, *path.parents)`` for the first directory containing ``.git``, else ``path``."""
    for candidate in (path, *path.parents):
        try:
            if (candidate / ".git").exists():
                return candidate
        except OSError:
            continue
    return path


def _resolve_git_metadata_dirs(git_root: Path) -> Tuple[Path, Path]:
    """Resolve ``(git_dir, common_dir)`` for a standard ``.git/`` dir or worktree pointer file."""
    dot_git = git_root / ".git"
    try:
        if dot_git.is_dir():
            return dot_git, dot_git
        if not dot_git.is_file():
            return dot_git, dot_git
        text = dot_git.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return dot_git, dot_git

    git_dir: Optional[Path] = None
    for line in text.splitlines():
        if line.startswith("gitdir:"):
            target = line[len("gitdir:") :].strip()
            if target:
                try:
                    target_path = Path(target)
                    git_dir = (
                        target_path
                        if target_path.is_absolute()
                        else (git_root / target_path)
                    ).resolve()
                except (OSError, ValueError):
                    return dot_git, dot_git
            break

    if git_dir is None:
        return dot_git, dot_git

    common_dir = git_dir
    commondir_file = git_dir / "commondir"
    try:
        if commondir_file.is_file():
            for line in commondir_file.read_text(
                encoding="utf-8", errors="replace"
            ).splitlines():
                common_target = line.strip()
                if common_target:
                    common_path = Path(common_target)
                    common_dir = (
                        common_path
                        if common_path.is_absolute()
                        else (git_dir / common_path)
                    ).resolve()
                    break
    except (OSError, ValueError):
        common_dir = git_dir

    return git_dir, common_dir


@functools.lru_cache(maxsize=128)
def _cached_ignored_dirs(
    resolved_root_str: str,
    gi_stat: Tuple[int, int, int],
    aw_gi_stat: Tuple[int, int, int],
    ex_stat: Tuple[int, int, int],
    index_stat: Tuple[int, int, int],
) -> frozenset[str]:
    ignored: set[str] = set(DEFAULT_IGNORED_DIR_NAMES)
    try:
        res = subprocess.run(
            [
                "git",
                "ls-files",
                "--others",
                "--ignored",
                "--exclude-standard",
                "--directory",
                "-z",
            ],
            cwd=resolved_root_str,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=False,
            check=False,
        )
        if res.returncode == 0:
            for item in res.stdout.decode("utf-8", errors="replace").split("\0"):
                clean = item.strip().rstrip("/")
                if clean:
                    ignored.add(clean)
            if _is_repository_untracked_backend(resolved_root_str):
                ignored.discard(".aw/records")
    except Exception:
        pass
    return frozenset(ignored)


def get_ignored_dirs(repo_root: Path) -> set[str]:
    """Return repo-relative POSIX paths of gitignored DIRECTORIES + default ignore sets."""
    repo_root = Path(repo_root)
    resolved_root_str = _resolved_root_str(str(repo_root))
    p = Path(resolved_root_str)
    git_root = _find_git_root(p)
    git_dir, common_dir = _resolve_git_metadata_dirs(git_root)
    gi_stat = _stat_token(git_root / ".gitignore")
    aw_gi_stat = _stat_token(git_root / ".aw" / ".gitignore")
    ex_stat = _stat_token(common_dir / "info" / "exclude")
    index_stat = _stat_token(git_dir / "index")
    return set(
        _cached_ignored_dirs(
            resolved_root_str, gi_stat, aw_gi_stat, ex_stat, index_stat
        )
    )


def _resolved_root(root: Path) -> Path:
    return Path(_resolved_root_str(str(root)))


_ALWAYS_IGNORED_PARTS = frozenset(
    (
        "tmp",
        ".tmp",
        "__pycache__",
        ".pytest_cache",
        ".ruff_cache",
        "node_modules",
        ".venv",
        "venv",
        ".git",
    )
)
_EXCLUDED_RECORD_DIR_SET = frozenset(layout.RECORD_SCAN_EXCLUDED_DIRS)


def is_ignored_path(
    path: Path,
    repo_root: Path,
    ignored_dirs: Optional[set[str]] = None,
    include_untracked: bool = False,
) -> bool:
    """Return True if path is within an ignored directory or matches ignore rules."""
    path_str = str(path)
    repo_str = str(repo_root)
    rel_posix: Optional[str] = None
    external_records_path = False
    if path_str == repo_str:
        rel_posix = ""
    elif path_str.startswith(repo_str + os.sep):
        rel_posix = path_str[len(repo_str) + 1 :].replace("\\", "/")
    elif repo_str == "." and not os.path.isabs(path_str):
        cand = path_str.replace("\\", "/")
        if cand.startswith("./"):
            cand = cand[2:]
        if ".." not in cand.split("/"):
            rel_posix = cand
    else:
        res_repo_str = _resolved_root_str(repo_str)
        if path_str == res_repo_str:
            rel_posix = ""
        elif path_str.startswith(res_repo_str + os.sep):
            rel_posix = path_str[len(res_repo_str) + 1 :].replace("\\", "/")

    if rel_posix is not None:
        rel_parts = tuple(p for p in rel_posix.split("/") if p)
        rel = rel_posix
    else:
        try:
            rel_path = path.relative_to(repo_root)
        except ValueError:
            try:
                rel_path = path.resolve().relative_to(_resolved_root(repo_root))
            except (ValueError, OSError):
                from agent_workflows.project_context import project_records_dir

                try:
                    rec_root = project_records_dir(repo_root)
                    sub_rel = path.resolve().relative_to(rec_root.resolve())
                    rel_path = Path(".aw") / "records" / sub_rel
                    external_records_path = True
                except (ValueError, OSError):
                    rel_path = Path(path.as_posix())
        rel_parts = rel_path.parts
        rel = rel_path.as_posix()

    if any(p in _ALWAYS_IGNORED_PARTS for p in rel_parts):
        return True

    if (
        len(rel_parts) >= 3
        and rel_parts[:2] == (".aw", "records")
        and rel_parts[2] in _EXCLUDED_RECORD_DIR_SET
    ) or (
        len(rel_parts) >= 2
        and rel_parts[0] == ".agents"
        and rel_parts[1] in _EXCLUDED_RECORD_DIR_SET
    ):
        return True

    if not include_untracked and "untracked" in rel_parts:
        return True

    effective_ignored_dirs: frozenset[str] | set[str]
    if external_records_path:
        # External records roots (companion/home) honor built-in excluded dirs (such as
        # `.aw/records/runs`) without inheriting target-repo `.aw/.gitignore` rules (e.g. `/records/`).
        effective_ignored_dirs = DEFAULT_IGNORED_DIR_NAMES
    elif ignored_dirs is None:
        effective_ignored_dirs = get_ignored_dirs(repo_root)
    else:
        effective_ignored_dirs = ignored_dirs
    if not effective_ignored_dirs:
        return False
    parts_list = rel.split("/")
    prefix = ""
    for part in parts_list:
        prefix = f"{prefix}/{part}" if prefix else part
        if prefix in effective_ignored_dirs:
            if include_untracked and "untracked" in prefix.split("/"):
                continue
            return True
    return False


def _is_excluded_record_dir(candidate: Path, base: Path, *, is_dir: bool) -> bool:
    try:
        parts = candidate.resolve().relative_to(base.resolve()).parts
    except (ValueError, OSError):
        return False
    dir_parts = parts if is_dir else parts[:-1]
    return any(part in layout.RECORD_SCAN_EXCLUDED_DIRS for part in dir_parts)


def iter_scan_files(
    repo_root: Path,
    scan_roots=SCAN_ROOTS,
    suffixes: Tuple[str, ...] = _TEXT_SUFFIXES,
) -> List[Path]:
    """Return every tracked-text file under the given scan roots (deterministic, sorted), skipping ignored dirs."""
    from agent_workflows.project_context import project_records_dir

    ignored_dirs = get_ignored_dirs(repo_root)
    files: List[Path] = []
    records_dir = project_records_dir(repo_root)
    agents_dir = repo_root / ".agents"
    for rel in scan_roots:
        if rel == ".aw/records" or rel.startswith(".aw/records/"):
            tail = rel[len(".aw/records/") :] if rel.startswith(".aw/records/") else ""
            p = records_dir / tail if tail else records_dir
        else:
            p = repo_root / rel
        if is_ignored_path(p, repo_root, ignored_dirs):
            continue
        if _is_excluded_record_dir(
            p, records_dir, is_dir=p.is_dir()
        ) or _is_excluded_record_dir(p, agents_dir, is_dir=p.is_dir()):
            continue
        if p.is_file():
            files.append(p)
        elif p.is_dir():
            excluded_names = set(layout.RECORD_SCAN_EXCLUDED_DIRS)
            for root_str, dirnames, filenames in os.walk(str(p)):
                root_path = Path(root_str)
                dirnames[:] = sorted(
                    d
                    for d in dirnames
                    if d not in excluded_names
                    and not is_ignored_path(root_path / d, repo_root, ignored_dirs)
                )
                for fname in filenames:
                    f = root_path / fname
                    if f.suffix not in suffixes:
                        continue
                    if is_ignored_path(f, repo_root, ignored_dirs):
                        continue
                    if f.is_file():
                        files.append(f)
    return sorted(set(files))


# --------------------------------------------------------------------------------------
# Area-parameterized dangling-citation detector
# --------------------------------------------------------------------------------------


class Dangler(NamedTuple):
    """A dangling citation: a citation whose id does not resolve to a current artifact."""

    file: Path
    line: int
    id6: str
    context: str


def find_dangling_citations_counted(
    repo_root: Path,
    *,
    current_ids: set,
    cite_matcher: Callable[[str], List[str]],
    exclude_root: Optional[Path] = None,
    scan_roots=SCAN_ROOTS,
) -> Tuple[List[Dangler], int]:
    """Return ``(danglers, files_examined)``: every CITATION (per ``cite_matcher``) whose id is not
    in ``current_ids``, plus how many files the scan actually read.

    Area-agnostic: the caller supplies ``current_ids`` (the resolvable ids for the area) and
    ``cite_matcher`` (a function ``str -> [id6, ...]`` that extracts only real citations, not bare
    words). ``exclude_root`` (optional) skips files under an area's own tree (e.g. do not scan
    research files for their own ids as citations). ``files_examined`` counts each scanned file
    that was not skipped by ``exclude_root`` and was successfully read (70poz-fay53/80cuy-qiv10). Pure and
    deterministic.
    """

    danglers: List[Dangler] = []
    files_examined = 0
    for f in iter_scan_files(repo_root, scan_roots):
        if exclude_root is not None:
            try:
                f.relative_to(exclude_root)
                continue  # inside the area's own tree; skip
            except ValueError:
                pass
        try:
            text = f.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        files_examined += 1
        for i, line in enumerate(text.splitlines(), start=1):
            for tok in cite_matcher(line):
                if tok not in current_ids:
                    danglers.append(Dangler(f, i, tok, line.strip()[:120]))
    return danglers, files_examined


def find_dangling_citations(
    repo_root: Path,
    *,
    current_ids: set,
    cite_matcher: Callable[[str], List[str]],
    exclude_root: Optional[Path] = None,
    scan_roots=SCAN_ROOTS,
) -> List[Dangler]:
    """Return every CITATION (per ``cite_matcher``) whose id is not in ``current_ids``.

    The uncounted view of :func:`find_dangling_citations_counted` (one scan loop).
    """

    return find_dangling_citations_counted(
        repo_root,
        current_ids=current_ids,
        cite_matcher=cite_matcher,
        exclude_root=exclude_root,
        scan_roots=scan_roots,
    )[0]


# --------------------------------------------------------------------------------------
# Generic drift record + --check conventions (the shape every area's --check reuses)
# --------------------------------------------------------------------------------------


class Drift(NamedTuple):
    """A drift finding for a ``--check`` gate.

    The first three fields (``location``/``rule``/``detail``) are the original, load-bearing shape:
    every existing producer constructs ``Drift(location, rule, detail)`` positionally and every
    existing consumer reads those three attributes, so they are UNCHANGED.

    The trailing fields (agentadhere Phase 1, IPD 80raw-xed61) enrich a finding with the versioned
    policy-schema metadata WITHOUT breaking any existing caller: they are all OPTIONAL with
    defaults, so a 3-argument ``Drift(loc, rule, detail)`` still works and the tuple's first three
    positions are identical. They are populated by ``check_engine.enrich_drift`` from the rule
    registry (they default empty, so an un-enriched Drift behaves exactly as before):

    * ``observed`` / ``required`` - the observed-vs-required state (findings 7.2);
    * ``recovery`` - the exact recovery command, when one exists;
    * ``assurance`` - the Phase-0 assurance class (``guidance`` / ``repository`` / ``authority``);
    * ``determinism`` - ``deterministic`` / ``heuristic`` / ``attested`` (how the result was reached);
    * ``severity`` - ``error`` / ``warning`` / ``info``.
    """

    location: str
    rule: str
    detail: str
    observed: str = ""
    required: str = ""
    recovery: str = ""
    assurance: str = ""
    determinism: str = ""
    severity: str = ""


def drift_exit_code(drift: List[Drift]) -> int:
    """The standard ``--check`` exit convention: 0 clean, 1 drift present. (2 = could-not-run is
    the caller's to return on an invocation/parse failure.)

    agentadhere Phase 1 (IPD 80raw-xed61): an ``info``-severity finding is ADVISORY (a detect-and-nudge,
    e.g. ``check.ipd-draft-ready-to-review``) and does NOT fail the gate; only error/warning-class
    findings drive the nonzero exit. A legacy 3-field ``Drift`` carries an empty ``severity`` and is
    therefore still treated as failing, so existing callers are unchanged.
    """

    return 1 if any(getattr(d, "severity", "") != "info" for d in drift) else 0


def aggregate_index_results(
    results: Sequence[CommandResult],
    *,
    check: bool,
    rc: int = 0,
) -> CommandResult:
    """Aggregate per-type index CommandResult objects into a single result for 'all'."""
    from agent_workflows.result_types import CommandResult

    exit_code = max([rc, *(r.exit_code for r in results)])
    diagnostics = [d for r in results for d in r.diagnostics]
    changes = [c for r in results for c in r.changes]
    if check:
        status = "conforms" if exit_code == 0 else "findings"
        applied = None
        complete = True
        summary = (
            "all index --check: clean"
            if exit_code == 0 and not diagnostics
            else f"{len(diagnostics)} finding(s) detected across all"
        )
        by_type = {
            (r.target or r.data.get("target", "")): {
                "status": r.status,
                "exit_code": r.exit_code,
                "findings": len(r.diagnostics),
            }
            for r in results
        }
    else:
        status = "findings" if exit_code == 1 else "ok"
        applied = any(bool(r.applied) for r in results)
        complete = all(r.complete for r in results)
        summary = "; ".join(r.summary for r in results if r.summary)
        by_type = {
            (r.target or r.data.get("target", "")): {
                "status": r.status,
                "exit_code": r.exit_code,
                "applied": bool(r.applied),
                "complete": r.complete,
                "count": r.data.get("count", 0),
                "noun": r.data.get("noun", ""),
                "json_changed": bool(r.data.get("json_changed", False)),
                "md_changed": bool(r.data.get("md_changed", False)),
                "index_dir": r.data.get("index_dir", ""),
            }
            for r in results
        }

    return CommandResult(
        command="index",
        target="all",
        status=status,
        exit_code=exit_code,
        summary=summary,
        applied=applied,
        changes=changes,
        diagnostics=diagnostics,
        data={"target": "all", "by_type": by_type},
        verified=True,
        complete=complete,
    )
