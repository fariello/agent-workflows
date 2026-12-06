"""The single reference matcher/rewriter + dangling-citation policy for every artifact type.

IPD 68fuf-sop72 (unifyfileio Order 03): before this module the three engines (`plans_refs`,
`research_refs`, `artifact_rename`) each re-implemented citation matching with DIFFERENT coverage -
research rewrote the full old filename ONLY, orphaning bare-stem citations a plans/generic rename
would have fixed - and the dangling checkers recognized different citation forms per type. This
module is the ONE place that:

* builds the ``RefEdit`` set for a rename/regroup ``name_map`` (old -> new), covering every
  FILENAME-derived citation form uniformly for every type:
    - the full filename (exact string),
    - the whole stem (the filename minus its trailing ``.md``; this also matches a range shorthand
      ``<stem>..NN`` because the stem is a hyphen-boundaried token), and
    - the legacy ``YYYYMMDD-HHMM-NN`` prefix stem when the old name carries one (preserving the
      pre-unification plans behavior for legacy plan names);
* applies those edits deterministically (full-name before stem);
* provides ONE dangling-citation matcher policy consumed by the shared
  ``artifact_core.find_dangling_citations`` engine: the explicit id6 handles (``PLAN-<id6>`` /
  ``RSCH-<id6>``) uniformly, plus a dead bare-filename citation (a filename that PARSES under the
  Order 01 grammar but no longer resolves via the Order 02 resolver). Per OQ-01 (human-resolved,
  option B) a setid citation is NOT treated as dangling.

INVARIANT (stable by design, never violated here): a bare ``<id6>`` token and a bare ``<setid>``
token are NEVER matched or rewritten - the id6 is carried into the new filename and ``- Id:`` /
``- Set:`` frontmatter is preserved, so those citations survive a rename unchanged.

Module placement (orchestrator ``51fim-rev61`` binding principle): this matcher imports the Order 01
naming authority (`artifact_naming`) to know what a stem IS and the Order 02 resolver (`selectors`)
to answer "does this cited name still exist?", so it MUST live in its OWN module, never in
`artifact_core` (which may be imported BY others but imports none of them). The import direction
flows toward core.

The stem-match uses the EXACT hyphen-aware negative lookaround from the pre-unification plans engine
(`(?<![0-9A-Za-z-])<escaped-stem>(?![0-9A-Za-z-])`), NOT a plain ``\\b``, so an embedded stem inside a
longer hyphenated token is never matched and byte-for-byte parity is preserved.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, Iterable, List, NamedTuple, Optional, Tuple

from agent_workflows import artifact_core as _core
from agent_workflows import artifact_naming as _naming
from agent_workflows import layout

# ----------------------------------------------------------------------------------------------
# Reference rewriting (E-02): full-name + whole-stem + legacy-prefix stem, map-driven, no id6/setid.
# ----------------------------------------------------------------------------------------------

FULL_NAME = "full-name"
BARE_STEM = "bare-stem"
FACETLESS_STEM = "facetless-stem"
"""Kind for facet-less stem edits (stem without .<facet>.md suffix).

Note: research_refs drops kind and re-derives FULL_NAME if old_name ends .md, else
BARE_STEM, so a research rename applies facetless-stem edits with _boundaried.
That is outcome-equivalent and affects only research records carrying a closed
facet (F-09).
"""

_SKIP_NAMES = layout.RECORD_SCAN_SKIP_NAMES


class RefEdit(NamedTuple):
    """A planned reference rewrite in one file.

    ``kind`` is ``full-name``, ``bare-stem``, or ``facetless-stem``; ``old``/``new`` are the exact strings to rewrite;
    ``hits`` is the occurrence count.
    """

    file: Path
    kind: str
    old: str
    new: str
    hits: int


def _whole_stem(name: str) -> str:
    """The filename minus its trailing ``.md`` (the whole stem; keeps any ``.<facet>`` segment so a
    ``...-slug.ipd`` citation is caught)."""

    return name[:-3] if name.endswith(".md") else name


def _facetless_stem(name: str) -> Optional[str]:
    """Return the facet-less stem of a dated record filename, else None.

    Strips a trailing ``.<facet>.md`` where ``<facet>`` is in
    ``artifact_naming.ARTIFACT_TYPE_FACETS``. Returns None unless ``name`` is a
    dated record name (matching ``parse_clustered`` or ``_LEGACY_TIMESTAMP_RE``).
    """
    if not (_naming.parse_clustered(name) or _naming._LEGACY_TIMESTAMP_RE.match(name)):
        return None
    for facet in _naming.ARTIFACT_TYPE_FACETS:
        suffix = f".{facet}.md"
        if name.endswith(suffix):
            return name[: -len(suffix)]
    return None


def _legacy_prefix_stem(name: str):
    """The legacy ``YYYYMMDD-HHMM-NN`` prefix of ``name`` if it has one, else None."""

    return _naming.legacy_stem_prefix(name)


def _boundaried(stem: str) -> "re.Pattern[str]":
    """The hyphen-aware negative-lookaround matcher for a literal stem (exact plans-engine regex)."""

    return re.compile(r"(?<![0-9A-Za-z-])" + re.escape(stem) + r"(?![0-9A-Za-z-])")


_FACETS_LOOKAHEAD = rf"(?!\.(?:{'|'.join(re.escape(f) for f in _naming.ARTIFACT_TYPE_FACETS)}|md)(?![0-9A-Za-z]))"


def _facetless_boundaried(stem: str) -> "re.Pattern[str]":
    """The hyphen-aware negative-lookaround matcher refusing following .<facet> or .md tokens."""

    return re.compile(
        r"(?<![0-9A-Za-z-])" + re.escape(stem) + r"(?![0-9A-Za-z-])" + _FACETS_LOOKAHEAD
    )


# A URL pinned to a commit (`.../blob/<sha>/<path>`, also `tree`/`raw`) names a file AS IT WAS at that
# commit, so it stays correct after any later rename and must never be rewritten: a rewrite would point
# the pinned commit at a name that did not exist in it. A Markdown link to one is masked WHOLE, label
# included, since the label describes the same pinned file. The masked span is excluded from both the
# planning count and the substitution, so a permalink is invisible to every rename.
_PINNED_PERMALINK_RE = re.compile(
    # A whole Markdown link whose target is pinned (its label describes the pinned file too), else
    # a bare pinned URL token.
    r"\[[^\]\n]*\]\([^)\s]*/(?:blob|tree|raw)/[0-9a-f]{7,40}/[^)\s]*\)"
    r"|\S*/(?:blob|tree|raw)/[0-9a-f]{7,40}/\S*"
)


_FENCE_RE = re.compile(r"^(\s*)(```|~~~)")


def _identity_restore(s: str) -> str:
    return s


def _mask_fenced_code(text: str):
    """Return (masked_text, restore) where every fenced code block is replaced by an inert token."""
    if "```" not in text and "~~~" not in text:
        return text, _identity_restore

    saved: List[str] = []
    lines = text.splitlines(keepends=True)
    out_parts: List[str] = []
    in_fence = False
    fence_marker = ""
    current_block: List[str] = []

    for line in lines:
        if not in_fence:
            m = _FENCE_RE.match(line)
            if m:
                in_fence = True
                fence_marker = m.group(2)
                current_block = [line]
            else:
                out_parts.append(line)
        else:
            current_block.append(line)
            m = _FENCE_RE.match(line)
            if m and m.group(2) == fence_marker:
                in_fence = False
                fence_marker = ""
                idx = len(saved)
                saved.append("".join(current_block))
                out_parts.append(f"\x00AWFENCEDCODE{idx}\x00")
                current_block = []

    if in_fence and current_block:
        idx = len(saved)
        saved.append("".join(current_block))
        out_parts.append(f"\x00AWFENCEDCODE{idx}\x00")

    masked = "".join(out_parts)

    def _restore(s: str) -> str:
        return re.sub(r"\x00AWFENCEDCODE(\d+)\x00", lambda m: saved[int(m.group(1))], s)

    return masked, _restore


def _mask_permalinks(text: str):
    """Return (masked_text, restore) where every pinned permalink is replaced by an inert token."""
    if "/blob/" not in text and "/tree/" not in text and "/raw/" not in text:
        return text, _identity_restore

    saved: List[str] = []

    def _hide(m: "re.Match[str]") -> str:
        saved.append(m.group(0))
        return f"\x00AWPERMALINK{len(saved) - 1}\x00"

    masked = _PINNED_PERMALINK_RE.sub(_hide, text)

    def _restore(s: str) -> str:
        return re.sub(r"\x00AWPERMALINK(\d+)\x00", lambda m: saved[int(m.group(1))], s)

    return masked, _restore


def count_legacy_prefix_records(repo_root: Path, prefix: str) -> int:
    """Count files under .aw/records/** starting with prefix + '-'."""
    from agent_workflows.project_context import project_records_dir

    records_dir = project_records_dir(repo_root)
    if not records_dir.is_dir():
        records_dir = repo_root / ".agents"
        if not records_dir.is_dir():
            return 0
    target_prefix = prefix + "-"
    ignored_dirs = _core.get_ignored_dirs(repo_root)
    count = 0
    for p in records_dir.rglob("*"):
        if not p.is_file():
            continue
        if p.name in _SKIP_NAMES:
            continue
        rel_parts = p.relative_to(records_dir).parts
        if any(
            part == "comms"
            or part in layout.RECORD_SCAN_EXCLUDED_DIRS
            or part.endswith(".data")
            for part in rel_parts[:-1]
        ):
            continue
        if _core.is_ignored_path(p, repo_root, ignored_dirs):
            continue
        if p.name.startswith(target_prefix):
            count += 1
    return count


def _index_records_facetless_stems(repo_root: Path) -> Dict[str, List[str]]:
    """Build a mapping of facet-less stem -> list of record filenames under .aw/records/**."""
    from agent_workflows.project_context import project_records_dir

    records_dir = project_records_dir(repo_root)
    if not records_dir.is_dir():
        records_dir = repo_root / ".agents"
        if not records_dir.is_dir():
            return {}
    ignored_dirs = _core.get_ignored_dirs(repo_root)
    index: Dict[str, List[str]] = {}
    for p in records_dir.rglob("*"):
        if not p.is_file():
            continue
        if p.name in _SKIP_NAMES:
            continue
        rel_parts = p.relative_to(records_dir).parts
        if any(
            part == "comms"
            or part in layout.RECORD_SCAN_EXCLUDED_DIRS
            or part.endswith(".data")
            for part in rel_parts[:-1]
        ):
            continue
        if _core.is_ignored_path(p, repo_root, ignored_dirs):
            continue
        stem = _facetless_stem(p.name)
        if stem is not None:
            index.setdefault(stem, []).append(p.name)
    return index


def _index_records_stems(
    repo_root: Path,
) -> Tuple[Dict[str, int], Dict[str, List[str]]]:
    """Walk records once to count legacy prefixes and index facet-less stems."""
    from agent_workflows.project_context import project_records_dir

    records_dir = project_records_dir(repo_root)
    if not records_dir.is_dir():
        records_dir = repo_root / ".agents"
        if not records_dir.is_dir():
            return {}, {}
    ignored_dirs = _core.get_ignored_dirs(repo_root)
    legacy_counts: Dict[str, int] = {}
    facetless_index: Dict[str, List[str]] = {}
    for p in records_dir.rglob("*"):
        if not p.is_file():
            continue
        if p.name in _SKIP_NAMES:
            continue
        rel_parts = p.relative_to(records_dir).parts
        if any(
            part == "comms"
            or part in layout.RECORD_SCAN_EXCLUDED_DIRS
            or part.endswith(".data")
            for part in rel_parts[:-1]
        ):
            continue
        if _core.is_ignored_path(p, repo_root, ignored_dirs):
            continue
        leg_prefix = _legacy_prefix_stem(p.name)
        if leg_prefix is not None:
            legacy_counts[leg_prefix] = legacy_counts.get(leg_prefix, 0) + 1
        stem = _facetless_stem(p.name)
        if stem is not None:
            facetless_index.setdefault(stem, []).append(p.name)
    return legacy_counts, facetless_index


def _compile_prefilter(tokens: Iterable[str]) -> Optional[re.Pattern[str]]:
    """Compile one minimal escaped literal alternation regex over ``tokens``."""
    ordered = sorted({t for t in tokens if t}, key=lambda t: (len(t), t))
    kept: List[str] = []
    for token in ordered:
        if any(prev in token for prev in kept):
            continue
        kept.append(token)
    if not kept:
        return None
    return re.compile("|".join(re.escape(t) for t in kept))


def plan_reference_rewrites_with_warnings(
    repo_root: Path,
    name_map: Dict[str, str],
    scan_roots=_core.REFERENCE_SCAN_ROOTS,
    suffixes: Tuple[str, ...] = _core._REFERENCE_TEXT_SUFFIXES,
) -> Tuple[List[RefEdit], List[str]]:
    """Plan reference rewrites and collect warnings for skipped shared legacy prefixes and stems.

    Returns (edits, warnings).
    """
    active_name_pairs: List[Tuple[str, str]] = [
        (o, n) for o, n in name_map.items() if o and o != n
    ]
    whole_stem_map: Dict[str, str] = {}
    legacy_stem_map: Dict[str, str] = {}
    facetless_stem_map: Dict[str, str] = {}
    shared_facetless_stems: Dict[str, int] = {}
    warnings: List[str] = []

    records_legacy_counts: Optional[Dict[str, int]] = None
    records_facetless_index: Optional[Dict[str, List[str]]] = None

    for old_name, new_name in active_name_pairs:
        o_whole, n_whole = _whole_stem(old_name), _whole_stem(new_name)
        if o_whole != old_name and len(o_whole) >= 6 and o_whole != n_whole:
            whole_stem_map[o_whole] = n_whole
        o_leg = _legacy_prefix_stem(old_name)
        if o_leg is not None:
            if records_legacy_counts is None or records_facetless_index is None:
                records_legacy_counts, records_facetless_index = _index_records_stems(
                    repo_root
                )
            rec_count = records_legacy_counts.get(o_leg, 0)
            if rec_count > 1:
                warn_msg = (
                    f"--- WARNING: legacy prefix '{o_leg}' is shared by {rec_count} artifacts; "
                    f"short-handle citations of it were NOT rewritten ---"
                )
                if warn_msg not in warnings:
                    warnings.append(warn_msg)
            else:
                m = _naming.parse_clustered_prefix(new_name)
                if m:
                    # Map a short legacy handle to the new short handle <date>-<set>-<nn>.
                    legacy_stem_map[o_leg] = (
                        f"{m.group('date')}-{m.group('set')}-{m.group('nn')}"
                    )
        o_facet = _facetless_stem(old_name)
        n_facet = _facetless_stem(new_name)
        if (
            o_facet is not None
            and n_facet is not None
            and o_facet != n_facet
            and o_facet != o_whole
            and o_facet not in facetless_stem_map
            and o_facet not in shared_facetless_stems
        ):
            if records_legacy_counts is None or records_facetless_index is None:
                records_legacy_counts, records_facetless_index = _index_records_stems(
                    repo_root
                )
            sibling_names = [
                name
                for name in records_facetless_index.get(o_facet, [])
                if name not in name_map
            ]
            rec_count = len(sibling_names)
            if rec_count >= 1:
                shared_facetless_stems[o_facet] = rec_count
            else:
                facetless_stem_map[o_facet] = n_facet

    compiled_bare: List[Tuple[str, str, re.Pattern[str]]] = [
        (old_stem, new_stem, _boundaried(old_stem))
        for stem_map in (whole_stem_map, legacy_stem_map)
        for old_stem, new_stem in stem_map.items()
    ]
    compiled_facetless: List[Tuple[str, str, re.Pattern[str]]] = [
        (old_stem, new_stem, _facetless_boundaried(old_stem))
        for old_stem, new_stem in facetless_stem_map.items()
    ]
    compiled_shared_facetless: List[Tuple[str, int, re.Pattern[str]]] = [
        (old_stem, count, _facetless_boundaried(old_stem))
        for old_stem, count in shared_facetless_stems.items()
    ]

    if not (
        active_name_pairs
        or compiled_bare
        or compiled_facetless
        or compiled_shared_facetless
    ):
        return [], warnings

    prefilter_tokens: List[str] = [old_name for old_name, _ in active_name_pairs]
    prefilter_tokens.extend(old_stem for old_stem, _, _ in compiled_bare)
    prefilter_tokens.extend(old_stem for old_stem, _, _ in compiled_facetless)
    prefilter_tokens.extend(old_stem for old_stem, _, _ in compiled_shared_facetless)
    prefilter_re = _compile_prefilter(prefilter_tokens)
    if prefilter_re is None:
        return [], warnings

    edits: List[RefEdit] = []
    for f in _core.iter_scan_files(repo_root, scan_roots, suffixes=suffixes):
        # `README.md` is scanned as a citing document (38fad-gis76), while `_SKIP_NAMES` excludes it
        # from `artifact_refs.dead_filename_citations`'s target-record enumeration loop.
        try:
            raw_text = f.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if not prefilter_re.search(raw_text):
            continue
        text, _restore_fenced = _mask_fenced_code(raw_text)
        text, _restore_permalinks = _mask_permalinks(text)
        if not prefilter_re.search(text):
            continue
        # (a) full filename.
        for old_name, new_name in active_name_pairs:
            if old_name in text:
                edits.append(
                    RefEdit(f, FULL_NAME, old_name, new_name, text.count(old_name))
                )
        # (b) whole stem (covers range shorthand); (c) legacy prefix stem. Both map-driven,
        # hyphen-boundaried. Merge so a stem is emitted once per (stem->new) mapping.
        for old_stem, new_stem, pat in compiled_bare:
            if old_stem in text:
                n = len(pat.findall(text))
                if n:
                    edits.append(RefEdit(f, BARE_STEM, old_stem, new_stem, n))
        # (d) facet-less stem. Map-driven, strict lookahead refusing following facet/md.
        for old_stem, new_stem, pat in compiled_facetless:
            if old_stem in text:
                n = len(pat.findall(text))
                if n:
                    edits.append(RefEdit(f, FACETLESS_STEM, old_stem, new_stem, n))
        # Sibling collision guard: emit warning only if a facet-less occurrence was found.
        for old_stem, count, pat in compiled_shared_facetless:
            if old_stem in text and pat.search(text):
                warn_msg = (
                    f"--- WARNING: stem '{old_stem}' is shared by {count} other artifact(s); "
                    f"facet-less citations of it were NOT rewritten ---"
                )
                if warn_msg not in warnings:
                    warnings.append(warn_msg)
    return edits, warnings


def plan_reference_rewrites(
    repo_root: Path,
    name_map: Dict[str, str],
    scan_roots=_core.REFERENCE_SCAN_ROOTS,
    suffixes: Tuple[str, ...] = _core._REFERENCE_TEXT_SUFFIXES,
) -> List[RefEdit]:
    """Plan every FILENAME-derived citation rewrite for a ``name_map`` (old filename -> new filename).

    Emits, per changed entry: (a) the full-name rewrite; (b) the whole-stem rewrite (old name minus
    ``.md`` -> new name minus ``.md``), which also covers the range shorthand ``<stem>..NN``;
    (c) the legacy ``YYYYMMDD-HHMM-NN`` prefix-stem rewrite when the old name has that prefix; and
    (d) the facet-less stem rewrite for dated records (filename minus ``.<facet>.md``), guarded
    against stems shared by sibling records. Stem rewrites are map-driven and hyphen-boundaried, so
    an unrelated same-grammar stem or an embedded stem inside a longer token is never matched. A
    bare id6/setid is never emitted.
    """
    edits, _ = plan_reference_rewrites_with_warnings(
        repo_root, name_map, scan_roots=scan_roots, suffixes=suffixes
    )
    return edits


def apply_reference_rewrites(edits: List[RefEdit], *, prefix: str = ".aw-ref-") -> None:
    """Apply planned rewrites per file: full-name first (most specific), then bare-stem, then facetless-stem."""

    def _edit_order(e: RefEdit) -> int:
        if e.kind == FULL_NAME:
            return 0
        if e.kind == BARE_STEM:
            return 1
        if e.kind == FACETLESS_STEM:
            return 2
        return 3

    by_file: Dict[Path, List[RefEdit]] = {}
    for e in edits:
        by_file.setdefault(e.file, []).append(e)
    for f, file_edits in by_file.items():
        try:
            text = f.read_text(encoding="utf-8")
        except OSError:
            continue
        text, restore_fenced = _mask_fenced_code(text)
        text, restore_permalinks = _mask_permalinks(text)
        for e in sorted(file_edits, key=_edit_order):
            if e.kind == FULL_NAME:
                text = text.replace(e.old, e.new)
            elif e.kind == FACETLESS_STEM:
                text = _facetless_boundaried(e.old).sub(e.new, text)
            else:
                text = _boundaried(e.old).sub(e.new, text)
        restored = restore_fenced(restore_permalinks(text))
        _core.atomic_write(f, restored, prefix=prefix)


def is_test_path(path: Path, repo_root: Path) -> bool:
    """True iff path lies under tests/."""
    try:
        rel = path.resolve().relative_to(repo_root.resolve()).as_posix()
    except ValueError:
        rel = path.as_posix()
    return rel == "tests" or rel.startswith("tests/")


def filter_test_edits_interactive(
    repo_root: Path,
    ref_edits: List[RefEdit],
    *,
    yes: bool = False,
) -> List[RefEdit]:
    """Partition ref_edits into tests/ and non-tests; if interactive and not yes, prompt before rewriting tests."""
    from agent_workflows.artifact_adopt import leak_gate_is_interactive

    test_edits = [e for e in ref_edits if is_test_path(e.file, repo_root)]
    if not test_edits:
        return ref_edits

    if yes or not leak_gate_is_interactive():
        return ref_edits

    other_edits = [e for e in ref_edits if not is_test_path(e.file, repo_root)]
    affected_files = sorted(
        {
            (
                e.file.resolve().relative_to(repo_root.resolve()).as_posix()
                if repo_root.resolve() in e.file.resolve().parents
                else e.file.as_posix()
            )
            for e in test_edits
        }
    )
    for f in affected_files:
        print(f"  {f}")
    try:
        ans = input("Rewrite citations in these test files? [Y/n] ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        ans = "n"

    if ans in ("", "y", "yes"):
        return ref_edits

    print("Dropped test file citation rewrites.")
    return other_edits


# ----------------------------------------------------------------------------------------------
# Dangling-citation matcher policy (E-03): id6 handles + dead bare-filename (via Order 02 resolver).
# ----------------------------------------------------------------------------------------------

# A bare artifact-filename token candidate (a conservative superset tested with the naming authority).
_FILENAME_TOKEN_RE = re.compile(r"\d{8}-[a-z0-9.\-]+\.md")


def make_cite_matcher(handle_prefix: str):
    """Return a ``cite_matcher(line) -> [id6, ...]`` recognizing the explicit ``<PREFIX>-<id6>``
    handle uniformly (e.g. ``PLAN-`` or ``RSCH-``). Bare-filename EXISTENCE danglers are handled
    separately by :func:`dead_filename_citations` (which needs the resolver), so this matcher stays
    a pure, resolver-free id-handle extractor usable by ``artifact_core.find_dangling_citations``.
    """

    pat = re.compile(
        r"(?<!\w)"
        + re.escape(handle_prefix)
        + r"-("
        + _core.ARTIFACT_ID_PATTERN
        + r")(?!\w)"
    )

    def _matcher(line: str) -> List[str]:
        return pat.findall(line)

    return _matcher


def _file_exists_on_disk(repo_root: Path, filename: str) -> bool:
    """True iff a file with basename ``filename`` exists anywhere under ``repo_root``,
    skipping standard ignored directories (.git, tmp, .venv, etc.)."""
    ignored_dirs = _core.get_ignored_dirs(repo_root)
    for p in repo_root.rglob(filename):
        if not _core.is_ignored_path(p, repo_root, ignored_dirs):
            return True
    return False


def dead_filename_citations(
    repo_root: Path,
    record_type: str = "any",
    *,
    exclude_root: Optional[Path] = None,
    scan_roots=_core.SCAN_ROOTS,
    suffixes: Tuple[str, ...] = _core._TEXT_SUFFIXES,
    verify_on_disk: Optional[bool] = None,
    exclude_tests: bool = False,
) -> List[_core.Dangler]:
    """Return every bare artifact-FILENAME citation whose target no longer resolves (OQ-01 option B).

    A token is a candidate only if it PARSES under the Order 01 naming authority (clustered, legacy,
    or dated-slug); it is DANGLING only if it does not name an existing file of ``record_type`` (a
    crisp per-file yes/no, low false-positive risk). setid citations are NOT checked (option C
    deferred). Files under ``exclude_root`` are skipped.

    The ``suffixes`` parameter defaults to ``artifact_core._TEXT_SUFFIXES`` (``(".md", ".txt")``),
    preserving byte-for-byte parity for existing per-type callers, while allowing callers to supply
    alternative extensions such as ``(".py",)`` to inspect packaged source (E-02).

    The sentinel ``record_type="any"`` (E-03) permits querying across all record types uniformly:
    under ``"any"``, a token is a candidate if it parses under ANY record type's naming authority
    (research, clustered, legacy timestamp, or dated slug). Specific per-type queries (e.g.
    ``"plans"``, ``"specs"``, ``"research"``) retain their strict per-type filter unchanged.

    The ``verify_on_disk`` parameter controls whether candidate citations not found in the
    cross-type record existence set are verified against the filesystem (E-08, Option b).
    Option (b) is chosen because it keeps the existing per-type existence set byte-identical and
    unwidened for existing callers, while checking the filesystem for the small set of unresolved
    candidates avoids false positives for valid files that live on disk outside ``selectors.record_dirs``
    (such as ``tools/ipdrunner/20260823-pending-ipds-overnight-execution-runbook.md``).
    When ``verify_on_disk`` is None, it defaults to True when ``record_type == "any"`` and False
    otherwise.

    When ``exclude_tests`` is True, test files matching ``test_*.py`` or ``*_test.py`` are skipped.

    Performance: the set of existing names+stems for the type is computed ONCE via the Order 02
    resolver's record dirs, then membership is a cheap lookup - never a per-token filesystem scan.
    """

    from agent_workflows import research_contract as _rc
    from agent_workflows import selectors as _sel

    if verify_on_disk is None:
        verify_on_disk = record_type == "any"

    # One pass: the set of every existing filename (and its stem) across ALL record types, so a
    # valid CROSS-TYPE citation (a name that exists in some other tree) is never flagged (D2).
    all_types = (
        "plans",
        "specs",
        "prompts",
        "backlog",
        "releases",
        "research",
        "walkthroughs",
        "roadmaps",
    )
    existing: set = set()
    for rt in all_types:
        for d in _sel.record_dirs(repo_root, rt):
            for p in d.rglob("*.md"):
                if p.name in _SKIP_NAMES:
                    continue
                if any(
                    part in layout.RECORD_SCAN_EXCLUDED_DIRS
                    for part in p.relative_to(d).parts[:-1]
                ):
                    continue
                if rt == "research" and _rc.companion_owner_stem(p, d) is not None:
                    continue
                existing.add(p.name)
                existing.add(p.name[:-3])  # stem form (citation may drop the .md)

    facet = _rp_type_facet(record_type) if record_type != "any" else None

    def _type_appropriate(tok: str) -> bool:
        """True iff ``tok`` is a citation-shaped name that BELONGS to ``record_type`` (so a
        cross-type name is never treated as a citation of this type - the spec-only-stem safeguard)."""

        if record_type == "any":
            parsed, _err = _rc.parse_name(tok)
            if parsed is not None:
                return True
            m = _naming.parse_clustered(tok)
            if m is not None:
                return True
            if bool(
                _naming._LEGACY_TIMESTAMP_RE.match(tok)
                or _naming._DATED_SLUG_FACET_RE.match(tok)
            ):
                return True
            return False

        if record_type == "research":
            parsed, _err = _rc.parse_name(tok)
            return parsed is not None
        # Generic clustered/legacy/dated types: the facet (if any) must match this type's facet;
        # a bare `.md` clustered name or a legacy/dated form is accepted for the plans/generic case.
        m = _naming.parse_clustered(tok)
        if m is not None:
            t = m.groupdict().get("type")
            return t is None or t == facet
        # legacy YYYYMMDD-HHMM-NN or dated-slug forms carry no facet -> only meaningful for plans.
        if record_type == "plans":
            return bool(
                _naming._LEGACY_TIMESTAMP_RE.match(tok)
                or _naming._DATED_SLUG_FACET_RE.match(tok)
            )
        return False

    danglers: List[_core.Dangler] = []
    for f in _core.iter_scan_files(repo_root, scan_roots, suffixes=suffixes):
        if exclude_tests and (
            f.name.startswith("test_") or f.name.endswith("_test.py")
        ):
            continue
        if exclude_root is not None:
            try:
                f.relative_to(exclude_root)
                continue
            except ValueError:
                pass
        try:
            text = f.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        for i, line in enumerate(text.splitlines(), start=1):
            for tok in _FILENAME_TOKEN_RE.findall(line):
                if not _type_appropriate(tok):
                    continue  # not a citation of THIS type (cross-type/prose) -> never dangling here
                stem = tok[:-3] if tok.endswith(".md") else tok
                if tok not in existing and stem not in existing:
                    if verify_on_disk and _file_exists_on_disk(repo_root, tok):
                        continue
                    danglers.append(_core.Dangler(f, i, tok, line.strip()[:120]))
    return danglers


def check_source_citations(
    repo_root: Path,
    scan_roots: Tuple[str, ...] = ("agent_workflows", "tools"),
) -> Tuple[List[_core.Dangler], int, int]:
    """Scan packaged source (agent_workflows/ and tools/, non-test .py only) for dangling citations.

    Returns (danglers, skipped_test_files_count, scanned_files_count).
    """
    skipped_tests = 0
    scanned_files = 0
    ignored_dirs = _core.get_ignored_dirs(repo_root)
    for root_rel in scan_roots:
        p = repo_root / root_rel
        if p.is_dir():
            for f in sorted(p.rglob("*.py")):
                if _core.is_ignored_path(f, repo_root, ignored_dirs):
                    continue
                if f.name.startswith("test_") or f.name.endswith("_test.py"):
                    skipped_tests += 1
                else:
                    scanned_files += 1
        elif p.is_file() and p.suffix == ".py":
            if not _core.is_ignored_path(p, repo_root, ignored_dirs):
                if p.name.startswith("test_") or p.name.endswith("_test.py"):
                    skipped_tests += 1
                else:
                    scanned_files += 1

    danglers = dead_filename_citations(
        repo_root,
        record_type="any",
        scan_roots=scan_roots,
        suffixes=(".py",),
        verify_on_disk=True,
        exclude_tests=True,
    )
    return danglers, skipped_tests, scanned_files


def _rp_type_facet(record_type: str):
    """The canonical ``.<facet>`` token for a record type (from the naming authority), or None."""

    return _naming.TYPE_FACET.get(record_type)


# ----------------------------------------------------------------------------------------------
# Scope-Paths citation rewriting for relocated records (IPD 10wac-hap97 E-03, E-04).
# ----------------------------------------------------------------------------------------------


def _is_pending_plan_file(path: Path, repo_root: Path) -> bool:
    """True iff path resolves to a pending plan under .aw/records/plans/pending/, .agents/, or external records."""
    from agent_workflows import project_context as _proj_ctx

    try:
        res = path.resolve()
    except OSError:
        return False
    if not res.name.endswith(".ipd.md"):
        return False
    try:
        ext_pending = (
            _proj_ctx.project_records_dir(repo_root) / "plans" / "pending"
        ).resolve()
        if res.is_relative_to(ext_pending) and res != ext_pending:
            return True
    except Exception:
        pass
    try:
        rel = res.relative_to(repo_root.resolve()).as_posix()
    except ValueError:
        return False
    return rel.startswith(".aw/records/plans/pending/") or rel.startswith(
        ".agents/records/plans/pending/"
    )


def classify_citing_plans_for_rewrite(
    repo_root: Path,
    candidate_files: "Iterable[Path]",
) -> Tuple[List[Path], List[Tuple[Path, str]]]:
    """Classify candidate citing plan files into rewritable vs must-skip under an in-flight guard (E-04).

    Fail CLOSED: a plan whose receipt file is present (at `ipd_lifecycle.receipt_path_for`, whether
    readable or corrupt) or whose `- Id:` is missing/unreadable is treated as IN-FLIGHT and skipped,
    because a wrong skip leaves a stale path string while a wrong rewrite strands an in-flight lane.
    Deliberately does NOT reuse `check_engine._receipt_is_live`, which fails safe in the advisory
    direction (treating unreachable/undeterminable receipts as NOT live).

    Returns (rewritable_files, skipped_files_with_reasons).
    """
    from agent_workflows import artifact_meta as _meta
    from agent_workflows import ipd_lifecycle as _life

    rewritable: List[Path] = []
    must_skip: List[Tuple[Path, str]] = []

    for path in candidate_files:
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            must_skip.append((path, f"cannot read plan file: {exc}"))
            continue

        plan_id = _meta.read_mirror_id6(text) or _meta.read_loose_id(text)
        if not plan_id:
            must_skip.append((path, "missing - Id:"))
            continue

        receipt_path = _life.receipt_path_for(repo_root, plan_id)
        if receipt_path.exists():
            must_skip.append((path, "live begin receipt present"))
            continue

        rewritable.append(path)

    return rewritable, must_skip


_PLAN_TREE_PREFIXES: Tuple[Tuple[str, ...], ...] = (
    (".aw", "records", "plans"),
    (".agents", "plans"),
)

# The reason `classify_citing_plans_for_rewrite` reports for a plan with no `- Id:` bullet.
_CLASSIFY_MISSING_ID_REASON = "missing - Id:"


def filter_in_flight_plan_edits(
    repo_root: Path, edits: "Iterable[Any]"
) -> Tuple[List[Any], List[str]]:
    """Drop every planned citation rewrite whose target is an IN-FLIGHT plan (IPD 18nit-muh29 E-02).

    A rename/regroup rewrites citations anywhere in a citing file, and a plan holding a begin receipt
    has its `Scope-Paths` AND its E/V action blocks frozen, so a rewrite there stales the receipt and
    strands the lane at finalize. Generic over any edit object exposing a `.file` path (both
    `artifact_refs.RefEdit` and `research_refs.RefEdit`). Liveness is decided ONLY by
    `classify_citing_plans_for_rewrite` (the 10wac-hap97 predicate), never re-implemented here.

    The WHOLE file is skipped (all its edits), not only `Scope-Paths` edits, because the frozen region
    also covers E/V action text. Non-plan files and plan files without a receipt are kept in their
    original order; with no receipts present the input is returned unchanged and no notes.

    Returns (kept_edits, skip_notes), one note per skipped file.
    """
    edit_list = list(edits)
    if not edit_list:
        return edit_list, []
    from agent_workflows import project_context as _proj_ctx

    root = repo_root.resolve()
    try:
        ext_plans_root: Optional[Path] = (
            _proj_ctx.project_records_dir(repo_root) / "plans"
        ).resolve()
    except Exception:
        ext_plans_root = None

    def _resolved(f: Any) -> Path:
        p = Path(f)
        if not p.is_absolute():
            p = repo_root / p
        return p.resolve()

    plan_files: Dict[Path, str] = {}
    for e in edit_list:
        res = _resolved(e.file)
        if res in plan_files:
            continue
        if not res.name.endswith(".ipd.md"):
            continue
        in_ext_plans = (
            ext_plans_root is not None
            and res.is_relative_to(ext_plans_root)
            and res != ext_plans_root
        )
        in_repo_plans = False
        if not in_ext_plans:
            try:
                rel = res.relative_to(root)
                in_repo_plans = any(
                    rel.parts[: len(pre)] == pre for pre in _PLAN_TREE_PREFIXES
                )
            except ValueError:
                in_repo_plans = False
        if in_ext_plans or in_repo_plans:
            plan_files[res] = _core.repo_relative_posix(res, root)
    if not plan_files:
        return edit_list, []

    _, must_skip = classify_citing_plans_for_rewrite(repo_root, list(plan_files))
    if not must_skip:
        return edit_list, []
    skip_reasons: Dict[Path, str] = {}
    for path, reason in must_skip:
        # A plan with no `- Id:` cannot hold a receipt (`ipd_lifecycle.begin` refuses to bind one to a
        # plan lacking a valid id6), so it cannot be in flight here. The 10wac-hap97 predicate fails closed
        # on it for the status setters; a rename must keep rewriting such a citing file as it always has.
        if reason == _CLASSIFY_MISSING_ID_REASON:
            continue
        skip_reasons.setdefault(path.resolve(), reason)

    kept = [e for e in edit_list if _resolved(e.file) not in skip_reasons]
    notes = [
        f"--- SKIPPED citation rewrite in {plan_files[p]}: {reason} "
        "(in-flight plan; fix the citation after it finalizes) ---"
        for p, reason in skip_reasons.items()
    ]
    return kept, notes


def plan_scope_path_reference_rewrites(
    repo_root: Path,
    path_map: Dict[str, str],
) -> Tuple[List[RefEdit], List[Tuple[Path, str]]]:
    """Plan Scope-Paths citation rewrites in pending plans for relocated records (E-03).

    Takes an `{old_repo_relative_path: new_repo_relative_path}` map. WHY PATH-KEYED: a status
    transition relocates the record to a new directory while leaving the filename byte-identical.
    The existing name-keyed rewriter (`plan_reference_rewrites`) begins its loop with
    `if old_name == new_name: continue`, making a name-keyed call `{name: name}` a pure no-op (F-01).
    Feeding it repo-relative paths bypasses that guard and reuses the existing matching logic (F-02).

    RESTRICTED TO PENDING PLANS AND SCOPE-PATHS:
    - Filters out executed plans, tests, and documentation files scanned by the bare planner (F-10).
    - Discovers pending plans from BOTH `plan_reference_rewrites` and `selectors.record_dirs` +
      `plans_index.plan_files`, so log-format plans whose `scope_paths` live only in
      `meta/<id6>.jsonl` are discovered even when the `.md` body has zero path mentions.
    - Rewrites ONLY `scope_paths`; prose mentions are historical citations left alone.
    - SKIPS with a reason any plan whose `Scope-Paths` already declares the destination path, preserving
      deliberate forward declarations (F-07/F-10).

    Returns (edits, skipped_plans_with_reasons).
    """
    from agent_workflows import artifact_meta as _meta
    from agent_workflows import ipd_schema as _schema
    from agent_workflows import plans_index as _plans_index
    from agent_workflows import selectors as _selectors

    if not any(old_p and old_p != new_p for old_p, new_p in path_map.items()):
        return [], []

    # Discover candidate pending plans from both text-scan edits and the plans directories
    # (post-cutover `scope_paths` lives in `meta/<id6>.jsonl` and may not appear in `.md` text).
    candidates_by_res: Dict[Path, Path] = {}
    for edit in plan_reference_rewrites(repo_root, path_map):
        if _is_pending_plan_file(edit.file, repo_root):
            candidates_by_res.setdefault(edit.file.resolve(), edit.file)
    for plans_dir in _selectors.record_dirs(repo_root, "plans"):
        for plan_p in _plans_index.plan_files(plans_dir):
            if _is_pending_plan_file(plan_p, repo_root):
                candidates_by_res.setdefault(plan_p.resolve(), plan_p)

    if not candidates_by_res:
        return [], []

    planned_edits: List[RefEdit] = []
    skipped: List[Tuple[Path, str]] = []
    meta_ctx = _meta.legacy_context(repo_root)

    with _meta.ephemeral_if_uninitialized():
        for res_key in sorted(candidates_by_res, key=lambda p: p.as_posix()):
            plan_file = candidates_by_res[res_key]
            raw_sp: Any = None
            try:
                plan_id6 = _meta.file_id6(plan_file)
            except (OSError, ValueError):
                plan_id6 = None
            if plan_id6:
                try:
                    raw_sp = (
                        _meta.read(plan_id6, project_context=meta_ctx).fields or {}
                    ).get("scope_paths")
                except Exception:
                    raw_sp = None
            if raw_sp is None:
                try:
                    raw_text = plan_file.read_text(encoding="utf-8")
                    raw_sp = (
                        _meta.read_text(raw_text, record_type="ipd").fields or {}
                    ).get("scope_paths")
                except (OSError, ValueError):
                    continue
            if raw_sp is None:
                continue

            raw_val = (
                ", ".join(str(x) for x in raw_sp)
                if isinstance(raw_sp, (list, tuple))
                else str(raw_sp)
            )
            declared_paths, is_grandfathered, _errs = _schema.parse_scope_paths(raw_val)
            if is_grandfathered:
                continue

            file_has_skip = False
            file_scope_edits: List[RefEdit] = []
            for old_path, new_path in path_map.items():
                if old_path not in declared_paths:
                    continue
                if new_path in declared_paths:
                    skipped.append(
                        (plan_file, "destination already declared in Scope-Paths")
                    )
                    file_has_skip = True
                    break
                file_scope_edits.append(
                    RefEdit(
                        file=plan_file,
                        kind=FULL_NAME,
                        old=old_path,
                        new=new_path,
                        hits=1,
                    )
                )

            if not file_has_skip and file_scope_edits:
                planned_edits.extend(file_scope_edits)

    return planned_edits, skipped


def apply_scope_path_reference_rewrites(
    repo_root: Path,
    edits: List[RefEdit],
    *,
    prefix: str = ".aw-ref-",
    _file_bytes_changed: Optional[set[Path]] = None,
) -> List[Path]:
    """Apply planned Scope-Paths reference rewrites to pending plans.

    Rewrites ONLY the `scope_paths` log field through one `artifact_meta.append` `set` event
    and `ipd_schema.parse_scope_paths`, leaving prose mentions and fenced blocks elsewhere in
    the file byte-identical and appending no workflow history entry.
    """
    from agent_workflows import artifact_meta as _meta
    from agent_workflows import ipd_schema as _schema

    by_file: Dict[Path, List[RefEdit]] = {}
    for e in edits:
        by_file.setdefault(e.file, []).append(e)

    modified_files: List[Path] = []
    meta_ctx = _meta.legacy_context(repo_root)
    with _meta.ephemeral_if_uninitialized():
        for plan_file, file_edits in by_file.items():
            try:
                plan_id6 = _meta.file_id6(plan_file)
                raw_sp = (
                    _meta.read(plan_id6, project_context=meta_ctx).fields or {}
                ).get("scope_paths")
            except (OSError, ValueError):
                continue
            if raw_sp is None:
                continue

            raw_val = (
                ", ".join(str(x) for x in raw_sp)
                if isinstance(raw_sp, (list, tuple))
                else str(raw_sp)
            )
            declared_paths, is_grandfathered, _errs = _schema.parse_scope_paths(raw_val)
            if is_grandfathered:
                continue

            edit_map = {e.old: e.new for e in file_edits}
            new_declared = [edit_map.get(p, p) for p in declared_paths]
            if new_declared == declared_paths:
                continue

            try:
                before_bytes: Optional[bytes] = plan_file.read_bytes()
            except OSError:
                before_bytes = None

            # Post-cutover `scope_paths` is a log field (spec 4.2): append one `set` event, which
            # leaves the file's prose byte-identical and adds no history line.
            res = _meta.append(
                plan_id6,
                [{"op": "set", "fields": {"scope_paths": new_declared}}],
                project_context=meta_ctx,
                actor={"tool": "aw"},
            )
            if not res.get("committed"):
                continue

            try:
                after_bytes: Optional[bytes] = plan_file.read_bytes()
            except OSError:
                after_bytes = None
            if _file_bytes_changed is not None and after_bytes != before_bytes:
                _file_bytes_changed.add(plan_file)

            modified_files.append(plan_file)

    return modified_files


def rewrite_scope_path_citations(
    repo_root: Path,
    path_map: Dict[str, str],
    *,
    guard_in_flight: bool = False,
    is_agent_or_json: bool = False,
    changes: Optional[List[Any]] = None,
    _file_bytes_changed: Optional[set[Path]] = None,
) -> Tuple[List[Path], List[Tuple[Path, str]]]:
    """High-level helper to plan, guard, apply, and report Scope-Paths citation rewrites (E-03, E-04, E-06).

    Returns (rewritten_files, skipped_files_with_reasons).
    """
    import sys
    from agent_workflows.result_types import Change

    planned_edits, initial_skips = plan_scope_path_reference_rewrites(
        repo_root, path_map
    )
    if not planned_edits and not initial_skips:
        return [], []

    candidate_files = sorted(set(e.file for e in planned_edits))
    if guard_in_flight:
        safe_files, guard_skips = classify_citing_plans_for_rewrite(
            repo_root, candidate_files
        )
        safe_file_set = set(safe_files)
        edits_to_apply = [e for e in planned_edits if e.file in safe_file_set]
        all_skips = initial_skips + guard_skips
    else:
        edits_to_apply = planned_edits
        all_skips = initial_skips

    rewritten_files = apply_scope_path_reference_rewrites(
        repo_root, edits_to_apply, _file_bytes_changed=_file_bytes_changed
    )

    # Reporting (E-06)
    for p in rewritten_files:
        rel = _core.repo_relative_posix(p, repo_root)
        ed = next((e for e in edits_to_apply if e.file == p), None)
        old_desc = ed.old if ed else ""
        new_desc = ed.new if ed else ""
        if is_agent_or_json:
            if changes is not None:
                changes.append(
                    Change(
                        path=rel,
                        kind="modify",
                        applied=True,
                        detail=f"rewrote Scope-Paths citation: {old_desc} -> {new_desc}",
                    )
                )
        else:
            sys.stdout.write(
                f"aw set: rewritten Scope-Paths citation in {rel} ({old_desc} -> {new_desc})\n"
            )

    for p, reason in all_skips:
        rel = _core.repo_relative_posix(p, repo_root)
        if is_agent_or_json:
            if changes is not None:
                changes.append(
                    Change(
                        path=rel,
                        kind="modify",
                        applied=False,
                        detail=f"skipped citation rewrite in {rel}: {reason}",
                    )
                )
        else:
            sys.stdout.write(f"aw set: skipped citation rewrite in {rel}: {reason}\n")

    return rewritten_files, all_skips


def post_relocation_citation_rewrite(
    repo_root: Path,
    old_rel_path: str,
    new_rel_path: str,
    *,
    is_agent_or_json: bool = False,
    changes: Optional[List[Any]] = None,
) -> List[str]:
    """Single shared post-relocation citation rewrite entrypoint called by relocating setters (E-05).

    Returns the list of repo-relative paths mutated by citation rewrites (companion
    `meta/<plan_id6>.jsonl` logs for log-format plans, plus any modified plan files).
    """
    if old_rel_path == new_rel_path:
        return []

    from agent_workflows import artifact_meta as _meta

    file_bytes_changed: set[Path] = set()
    rewritten_files, _ = rewrite_scope_path_citations(
        repo_root,
        {old_rel_path: new_rel_path},
        guard_in_flight=True,
        is_agent_or_json=is_agent_or_json,
        changes=changes,
        _file_bytes_changed=file_bytes_changed,
    )
    meta_ctx = _meta.legacy_context(repo_root)
    records_root = Path(meta_ctx.logical_roots["records"])
    root_res = repo_root.resolve()
    res: List[str] = []
    for p in rewritten_files:
        try:
            plan_id6: Optional[str] = _meta.file_id6(p)
        except (OSError, ValueError):
            plan_id6 = None
        log_path = (records_root / "meta" / f"{plan_id6}.jsonl") if plan_id6 else None
        if log_path is not None and log_path.is_file():
            try:
                log_rel: str = log_path.resolve().relative_to(root_res).as_posix()
            except ValueError:
                log_rel = log_path.resolve().as_posix()
            if log_rel not in res:
                res.append(log_rel)
            if p in file_bytes_changed:
                try:
                    rel = p.resolve().relative_to(root_res).as_posix()
                except ValueError:
                    rel = p.as_posix()
                if rel not in res:
                    res.append(rel)
        else:
            try:
                rel = p.resolve().relative_to(root_res).as_posix()
            except ValueError:
                rel = p.as_posix()
            if rel not in res:
                res.append(rel)
    return res
