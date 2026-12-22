"""The single filename-grammar authority for every canonical artifact type (IPD 48foh-kop83).

This module is the ONLY place in the ``agent_workflows`` package that knows how an artifact
filename is SHAPED. It owns, exactly once:

* the ONE clustered grammar ``YYYYMMDD-<set-id>-<NN>-<id6>-<slug>[.<facet>].md`` (``_CLUSTERED_RE``);
* the ONE closed facet enum ``ARTIFACT_TYPE_FACETS`` (the ``.<type>.md`` tokens: ``ipd``,
  ``prompt``, ``spec``, ``walkthrough``, ``roadmap``, ``backlog``, ``comms``, ``release``,
  ``review``, ``other``) - the canonical facet POLICY is CLOSED (OQ-03 resolved by the Order 01
  executor: reject unknown/typo facets, matching ``check_engine._TYPE_FACET`` and the shipped
  normalizer). NOTE that ``ARTIFACT_TYPE_FACETS`` (which names are LEGAL) and ``TYPE_FACET`` (which
  record types have a status lifecycle) are deliberately NOT mirrors of each other: ``review`` is a
  legal facet with no ``TYPE_FACET`` entry (revgate Order 01), just as research has its own grammar;
* the ONE legacy ``YYYYMMDD-HHMM-NN-<slug>[.<facet>].md`` timestamp form (``_LEGACY_TIMESTAMP_RE``);
* the ONE walkthrough dated/bare ``-walkthrough.md`` suffix forms (kept for rename back-compat) and
  the canonical ``.walkthrough.md`` FACET form (OQ-02 resolved: walkthroughs are uniform-facet);
* the ONE dated-slug ``YYYYMMDD-<slug>[.<facet>].md`` form (``_DATED_SLUG_FACET_RE``);
* the ONE permissive ``_UNIFORM_RE`` used ONLY by the rename builder, which accepts an OPEN facet
  ``[a-z0-9.-]+`` so a pre-existing name that ``artifact_rename`` accepted before still renames
  (byte-for-byte behavior preservation, see the golden suite); the CANONICAL clustered grammar
  stays CLOSED;
* research's own ``YYYYMMDD-<set-id>-<NN>-<id6>-<slug>[.<model>].<kind>.md`` grammar, delegated to
  ``research_contract`` (research is a type WITH extra facets, not the plans grammar).

Every builder and validator in the package imports from HERE instead of re-encoding the grammar, so
it is structurally impossible for a builder to emit a name a validator rejects (they share one
definition). The grammar itself is unchanged: every name produced or accepted before this module
existed is produced or accepted identically (the round-trip property is asserted behaviorally by
``tests/test_artifact_naming_round_trip.py`` while the structural single-source property remains
unguarded, having been asserted in ``tests/test_naming_authority_single_source.py`` deleted in
``19313eed`` and deliberately not restored as a source-reading pin, P16; the pre-refactor golden
snapshot that guarded the migration was retired once the migration landed).

Placement (OQ-01 resolved by the Order 01 executor): this authority lives in its OWN module and
imports only ``artifact_core`` primitives (``kebab``); it never imports the selector resolver or the
reference matcher, and ``artifact_core`` never imports THIS module - the import direction flows
toward core (orchestrator 51fim-rev61 module-placement principle). Pure, stdlib-only, Python 3.9
compatible.

id6-less legacy types (OQ documentation requirement): walkthroughs adopt the id6-clustered
grammar going forward under the ``walkthrough_id6`` cutover with pre-cutover legacy names
grandfathered, releases mint an id6 at creation (``releases.render_release`` calls ``_core.mint_id6``),
and roadmaps have no producer and are clustered by convention (the checker does not enforce id6
for roadmaps).

Specs are NO LONGER in that id6-less set going forward (IPD 88div-fin86): ``aw specs new`` mints an id6
and emits the id6-clustered ``.spec.md`` name via :func:`build_clustered_name`, and the checker
enforces the clustered grammar for specs dated at/after the repository's dynamic spec_id6 cutover
date (resolved dynamically via ``config.resolve_cutover_date`` / ``check_engine.SPEC_ID6_CUTOVER_DATE``).
Pre-cutover legacy ``YYYYMMDD-HHMM-NN-<slug>.spec.md`` names remain valid (grandfathered) and can be
converted on demand with ``aw rename specs <legacy> --to-id6``.

PROMPTS ARE ALSO OUT OF THAT SET going forward (IPD 76pux-ber13), on the same pattern and for the same
reason a spec needed it: an artifact with no id6 is unresolvable by every `aw` verb, which for a
staged prompt means it cannot be cited by the research report it produced. ``aw prompts new`` mints an
id6 and emits the id6-clustered ``.prompt.md`` name via :func:`build_clustered_name`, and the checker
enforces the clustered grammar for prompts dated at/after the repository's ``prompt_id6`` cutover
(``config.resolve_cutover_date`` / ``check_engine.PROMPT_ID6_CUTOVER_DATE``). Pre-cutover legacy
``YYYYMMDD-HHMM-NN-<slug>.prompt.md`` names remain valid (grandfathered) and convert on demand with
``aw rename prompts <legacy> --to-id6``. NOTE the id6 destination differs by type: a spec gets a
``- Id:`` front-matter bullet, while a prompt's id6 goes inside its single
``<!-- aw-prompt: ... -->`` comment, because a bullet would be visible text above the prompt body
(approved spec ``20260808-24koj-nax18-01-24koj-nax18-prompt-purity-lint`` R1/P4). This REVERSES IPD ``99xuj-yas97`` OQ-02 on
the maintainer's explicit instruction (2026-09-20), which was a resolved choice on the evidence then
available and not an oversight.
"""

from __future__ import annotations

import re
from typing import Any, Iterable, NamedTuple, Optional, Tuple

from agent_workflows import artifact_core as _core

# --------------------------------------------------------------------------------------
# The single facet enum (the `.<type>.md` tokens). CLOSED policy (OQ-03).
# --------------------------------------------------------------------------------------

# The uniform artifact-type facets (spec 20260817-39zak-xis24-01): the TYPE signal in the filename as
# `<...>.<type>.md`. A CLOSED enum so a dotted slug is never mis-parsed as a facet. Research keeps
# its own richer `[.<ace>][.<model>].<kind>.md` naming and is NOT in this set.
ARTIFACT_TYPE_FACETS = (
    "ipd",
    "prompt",
    "spec",
    "walkthrough",
    "roadmap",
    "backlog",
    "comms",
    "release",
    "review",
    "other",
)
_FACET_ALT = "|".join(ARTIFACT_TYPE_FACETS)

# Decision D177 closed Agent Coding Environment (ACE) attribution facet tuple (spec 37jip-mej96 R-94).
# Single source of truth imported by research_contract, model_vocab, and parse_attributed.
ACES: Tuple[str, ...] = ("opencode", "agy", "codex", "claude")

# Map a record type (plural, as used by check/status) to its canonical facet token.
#
# DELIBERATELY NOT a mirror of ARTIFACT_TYPE_FACETS (revgate Order 01 / 57mir-sis78, E-01 option b): this
# map is ITERATED, not merely looked up, so an entry here is a behavioral claim that the type has a
# STATUS LIFECYCLE. `status_set.detect_artifact_type` loops every item and returns the matched type,
# which would make `aw set` accept the file as status-settable. A `review` findings artifact has NO
# status lifecycle (its state is its Verdict plus per-finding Decision values, not a `- Status:`
# bullet), and nothing that consumes a `.review.md` needs the plural->facet mapping: the writer
# builds its own name via `build_clustered_name` and the parser is handed a path. So `reviews` is
# ABSENT here on purpose, and `status_set.py` needs no `reviews` exemption beside its `comms` one.
# If a future consumer genuinely needs the mapping, add it here AND add the matching skip in
# `status_set.detect_artifact_type`, or `aw set` will silently accept a review file.
TYPE_FACET = {
    "plans": "ipd",
    "specs": "spec",
    "prompts": "prompt",
    "backlog": "backlog",
    "walkthroughs": "walkthrough",
    "roadmaps": "roadmap",
    "releases": "release",
    "comms": "comms",
    "other": "other",
}

# --------------------------------------------------------------------------------------
# The single grammar regexes.
# --------------------------------------------------------------------------------------

# The CANONICAL clustered grammar: YYYYMMDD-<set-id>-<NN>-<id6>-<slug>[.<type>].md with a CLOSED
# facet enum, and a bare `.md` remains valid (permanent dual-read). The set id and the slug are STRICT
# kebab-case: no leading, trailing or doubled hyphen (maintainer ruling 2026-11-09). That is the rule
# `normalize_plan_names` always enforced; this grammar used to be looser, so 8 tracked records with a
# trailing-hyphen slug were valid here and invalid to `aw ipd lint`. They were renamed in the same
# change, and `artifact_core.kebab_slug` now prevents a cut from producing one.
_CLUSTERED_RE = re.compile(
    r"\A(?P<date>\d{8})-(?P<set>[a-z0-9]+(?:-[a-z0-9]+)*?)-(?P<nn>\d{2,3})-(?P<id6>"
    + _core.ARTIFACT_ID_PATTERN
    + r")-(?P<slug>[a-z0-9]+(?:-[a-z0-9]+)*)"
    r"(?:\.(?P<type>" + _FACET_ALT + r"))?\.md\Z",
    re.ASCII,
)

# The PERMISSIVE uniform form used ONLY by the rename builder: an OPEN facet `[a-z0-9.-]+`. This
# preserves the pre-refactor `artifact_rename._UNIFORM_RE` acceptance (a name with an arbitrary
# facet still renames). The canonical clustered grammar above stays CLOSED.
_UNIFORM_RE = re.compile(
    r"\A(?P<date>\d{8})-(?P<set>[a-z0-9-]+?)-(?P<nn>\d{2,3})-(?P<id6>"
    + _core.ARTIFACT_ID_PATTERN
    + r")-(?P<slug>[a-z0-9-]+)"
    r"(?:\.(?P<facet>[a-z0-9.-]+))?\.md\Z",
    re.ASCII,
)

# Shared slug-and-facet tail for legacy timestamp and dated-slug filenames:
# when the final dot-separated segment before `.md` is in `ARTIFACT_TYPE_FACETS`,
# earlier dot-separated segments fold into `slug` and the known facet lands in `facet`.
# Otherwise, the fallback keeps any unknown or research trailing suffix in `facet`.
_LEGACY_SLUG_FACET_TAIL = (
    r"(?P<slug>[a-z0-9-]+(?:\.[a-z0-9-]+)*(?=\.(?:"
    + _FACET_ALT
    + r")\.md\Z)|[a-z0-9-]+)(?:\.(?P<facet>[a-z0-9.-]+))?\.md\Z"
)

# The legacy timestamp form: YYYYMMDD-HHMM-NN-<slug>[.<facet>].md (open facet, as artifact_rename).
_LEGACY_TIMESTAMP_RE = re.compile(
    r"\A(?P<date>\d{8})-(?P<hhmm>\d{4})-(?P<nn>\d{2})-" + _LEGACY_SLUG_FACET_TAIL
)

# Walkthrough SUFFIX forms (kept for rename back-compat; the canonical builder emits the FACET form).
_WALKTHROUGH_DATED_RE = re.compile(
    r"\A(?P<date>\d{8})-(?P<slug>[a-z0-9-]+)-walkthrough\.md\Z"
)
_WALKTHROUGH_BARE_RE = re.compile(r"\A(?P<slug>[a-z0-9-]+)-walkthrough\.md\Z")

# The dated-slug form: YYYYMMDD-<slug>[.<facet>].md.
_DATED_SLUG_FACET_RE = re.compile(r"\A(?P<date>\d{8})-" + _LEGACY_SLUG_FACET_TAIL)

# ORDER WIDTH (maintainer ruling 2026-11-09): `NN` is TWO OR THREE digits. Two digits is the form a
# Set of at most 100 plans has always used and every existing name keeps; a Set past Order 99 (the
# metastore Set reached 279 after its step-complexity split) needs a third digit. Measured before the
# change: all 4,473 tracked two-digit clustered names parse identically under `\d{2,3}`, because the
# id6 is exactly 6 characters and hyphens delimit every field. The builder pads to 2 and lets 100+
# take its natural width, so no existing name changes.
#
# The shared clustered CORE (no facet, no `.md`): YYYYMMDD-<set-id>-<NN>-<id6>-<slug>. Research's
# grammar is this core followed by its own `.<model>.<kind>.md` facets; research re-exports THIS so
# the core is defined once here and the `.<model>.<kind>` assembly stays in research_contract.
_CORE_RE = re.compile(
    r"\A(?P<date>\d{8})-(?P<set>[a-z0-9-]+?)-(?P<nn>\d{2,3})-(?P<id6>"
    + _core.ARTIFACT_ID_PATTERN
    + r")-(?P<slug>[a-z0-9-]+)\Z",
    re.ASCII,
)

# The clustered IDENTITY PREFIX: `YYYYMMDD-<set-id>-<NN>-<id6>-`, anchored at the START only, with no
# constraint on the tail. Defined HERE, in the authority, and re-exported by any consumer that needs
# it, for the same single-source reason `_CORE_RE` is (a second private copy of this grammar is
# precisely the defect attcor `83tuz-din21` E-08 removed from `attention.py`, where a `[A-Za-z0-9]+` set id
# silently rejected the hyphen this module's own builder PRODUCES).
#
# WHY A PREFIX FORM IS NEEDED AT ALL, since `parse_clustered` already exists: that function anchors at
# the tail (`\Z`) with a CLOSED facet enum, so it correctly REJECTS a name whose facets it does not
# own, such as research's `.<model>.<kind>.md`. A consumer that only wants the (set, order) IDENTITY
# of such a name has a well-formed prefix to read and no legal way to read it. This is that way.
#
# THE LAZY QUANTIFIER IS LOAD-BEARING, exactly as in `_CORE_RE`: a greedy `[a-z0-9-]+` reads
# `20260101-foo-12-abc123-bar-01-def456-slug` as set `foo-12-abc123-bar` / order `01`, disagreeing
# with this module's own canonical reading of set `foo` / order `12`.
_CLUSTERED_PREFIX_RE = re.compile(
    r"\A(?P<date>\d{8})-(?P<set>[a-z0-9-]+?)-(?P<nn>\d{2,3})-(?P<id6>"
    + _core.ARTIFACT_ID_PATTERN
    + r")-",
    re.ASCII,
)


def parse_clustered_prefix(name: str):
    """Return the ``re.Match`` for the clustered IDENTITY PREFIX of ``name``, or ``None``.

    Exposes ``date``, ``set``, ``nn`` and ``id6``. Use this ONLY when the tail is legitimately not the
    canonical closed-facet form (research's `.<model>.<kind>.md`); prefer `parse_clustered`, which
    validates the WHOLE name, whenever the name is supposed to be canonical.
    """

    return _CLUSTERED_PREFIX_RE.match(name)


# --------------------------------------------------------------------------------------
# BUILD: the one clustered-name builder.
# --------------------------------------------------------------------------------------


def build_clustered_name(
    *,
    date: str,
    set_id: str,
    order: int,
    id6: str,
    slug: str,
    artifact_type: Optional[str] = None,
) -> str:
    """Assemble a clustered filename ``YYYYMMDD-<set-id>-<NN>-<id6>-<slug>[.<type>].md``.

    When ``artifact_type`` is one of ``ARTIFACT_TYPE_FACETS`` the uniform ``.<type>`` facet is
    appended; when ``None`` (or empty) the bare ``.md`` form is produced (backward-compatible).
    Raises ``ValueError`` for an unknown ``artifact_type``.
    """

    facet = ""
    if artifact_type:
        if artifact_type not in ARTIFACT_TYPE_FACETS:
            raise ValueError(f"unknown artifact_type {artifact_type!r}")
        facet = f".{artifact_type}"
    return (
        f"{date}-{_core.kebab(set_id)}-{order:02d}-{id6}-{_core.kebab(slug)}{facet}.md"
    )


# --------------------------------------------------------------------------------------
# PARSE / VALIDATE: the one clustered parser + conformance wrapper.
# --------------------------------------------------------------------------------------


def parse_clustered(name: str):
    """Return the ``re.Match`` for the CANONICAL (closed-facet) clustered grammar, or ``None``.

    The match exposes groups ``date``, ``set``, ``nn``, ``id6``, ``slug``, and ``type`` (the facet,
    or ``None`` for a bare ``.md``). An unknown/typo facet does NOT match (closed enum, OQ-03).
    """

    return _CLUSTERED_RE.match(name)


#: The legacy timestamp form as the PLAN-NAME conformance rule reads it: strict kebab slug and the
#: CLOSED facet set (no `review`/`other` facet), exactly the rule `normalize_plan_names` always
#: applied. `_LEGACY_TIMESTAMP_RE` above stays OPEN (it must also read comms message names such as
#: `<date>-<hhmm>-NN-<sender>--to--<recipient>...md`), so conformance and recognition are two named
#: rules here rather than two private copies elsewhere.
_LEGACY_TIMESTAMP_CONFORMANT_RE = re.compile(
    r"\A(?P<date>\d{8})-(?P<hhmm>\d{4})-(?P<nn>\d{2})-(?P<slug>[a-z0-9]+(?:-[a-z0-9]+)*)"
    r"(?:\.(?P<type>ipd|prompt|spec|walkthrough|roadmap|backlog|comms|release))?\.md\Z"
)


#: PRE-STANDARD legacy shapes that `normalize_plan_names --apply` can rename into the canonical form
#: (ordered; first match wins). Each yields a date (or y/mo/d), an optional time or NN, and a slug.
LEGACY_RENAMABLE_RES = (
    # YYYYMMDD-HHMM-<slug>  (time, no NN): 4-digit group
    re.compile(r"^(?P<date>\d{8})-(?P<time>\d{4})-(?P<slug>.+)\.md$"),
    # YYYYMMDD-NN-<slug>    (NN, no time): 2-digit group
    re.compile(r"^(?P<date>\d{8})-(?P<nn>\d{2})-(?P<slug>.+)\.md$"),
    # YYYY-MM-DD-NN-<slug>  (hyphenated date + NN)
    re.compile(
        r"^(?P<y>\d{4})-(?P<mo>\d{2})-(?P<d>\d{2})-(?P<nn>\d{2})-(?P<slug>.+)\.md$"
    ),
    # YYYY-MM-DD-<slug>     (hyphenated date)
    re.compile(r"^(?P<y>\d{4})-(?P<mo>\d{2})-(?P<d>\d{2})-(?P<slug>.+)\.md$"),
    # YYYYMMDD-<slug>       (date only)
    re.compile(r"^(?P<date>\d{8})-(?P<slug>.+)\.md$"),
)


class LegacyPlanName(NamedTuple):
    date: Optional[str]  # compact YYYYMMDD, or None if the name has no leading date
    time: Optional[str]  # HHMM if present in the name, else None
    nn: Optional[str]  # NN if present in the name, else None
    slug: str
    conformant: bool


def parse_legacy_plan_name(filename: str) -> Optional[LegacyPlanName]:
    """Parse a filename matching the canonical legacy timestamp or a renamable legacy shape.

    Strips at most one closed-enum type facet from ``ARTIFACT_TYPE_FACETS`` before matching
    ``_LEGACY_TIMESTAMP_CONFORMANT_RE`` or ``LEGACY_RENAMABLE_RES``. Returns a
    ``LegacyPlanName`` with a compact ``YYYYMMDD`` ``date`` (normalizing hyphenated
    ``YYYY-MM-DD`` dates), or ``None`` when ``filename`` matches no recognized legacy shape.
    """

    for facet in ARTIFACT_TYPE_FACETS:
        suffix = f".{facet}.md"
        if filename.endswith(suffix):
            filename = filename[: -len(suffix)] + ".md"
            break

    m = _LEGACY_TIMESTAMP_CONFORMANT_RE.match(filename)
    if m:
        return LegacyPlanName(
            m.group("date"), m.group("hhmm"), m.group("nn"), m.group("slug"), True
        )
    for rx in LEGACY_RENAMABLE_RES:
        m = rx.match(filename)
        if not m:
            continue
        gd = m.groupdict()
        if "date" in gd and gd.get("date"):
            date = gd["date"]
        else:
            # Hyphenated YYYY-MM-DD -> compact YYYYMMDD (no hyphens survive into date).
            date = f"{gd['y']}{gd['mo']}{gd['d']}"
        return LegacyPlanName(date, gd.get("time"), gd.get("nn"), gd["slug"], False)
    return None


def parse_legacy_timestamp(name: str):
    """Return the ``re.Match`` for a legacy ``YYYYMMDD-HHMM-NN-<slug>[.<facet>].md`` name, or None.

    Groups: ``date``, ``hhmm``, ``nn``, ``slug``, ``facet``. Recognition only (open facet)."""

    return _LEGACY_TIMESTAMP_RE.match(name)


def is_legacy_timestamp_conformant(name: str) -> bool:
    """True for a legacy timestamp name that the plan-name rules accept as conformant."""

    return _LEGACY_TIMESTAMP_CONFORMANT_RE.match(name) is not None


_LEGACY_STEM_PREFIX_RE = re.compile(r"\A(\d{8}-\d{4}-\d{2})-")


def legacy_stem_prefix(name: str) -> Optional[str]:
    """The ``YYYYMMDD-HHMM-NN`` stem a legacy timestamp name starts with, or None."""

    m = _LEGACY_STEM_PREFIX_RE.match(name or "")
    return m.group(1) if m else None


def identity_parts(name: str) -> Optional[Tuple[str, str, str, str]]:
    """``(date, set, order, id6)`` from the leading identity of a clustered name, or None.

    Reads only the identity prefix ``YYYYMMDD-<set>-<NN>-<id6>-``, so it also works for names whose
    tail is not the canonical closed facet (research `.<model>.<kind>.md`, attributed names). The
    one reader every display surface (attention board, run viewer) uses for its Set/Order/id6
    columns, so a grammar change reaches them with no second edit."""

    m = _CLUSTERED_PREFIX_RE.match(name or "") or _IDENTITY_NO_SLUG_RE.match(name or "")
    if m is None:
        return None
    return m.group("date"), m.group("set"), m.group("nn"), m.group("id6")


#: The identity with NO slug: `YYYYMMDD-<set>-<NN>-<id6>` followed by a facet or the end (a display
#: surface is handed such stems, and a short record name may omit the slug).
_IDENTITY_NO_SLUG_RE = re.compile(
    r"\A(?P<date>\d{8})-(?P<set>[a-z0-9-]+?)-(?P<nn>\d{2,3})-(?P<id6>"
    + _core.ARTIFACT_ID_PATTERN
    + r")(?=\.|\Z)",
    re.ASCII,
)


def legacy_identity_parts(name: str) -> Optional[Tuple[str, str, str]]:
    """``(date, order, slug)`` of a legacy ``YYYYMMDD-HHMM-NN-<slug>`` name (no id6, no Set), or None."""

    m = re.match(r"\A(\d{8})-\d{4}-(\d{2})-([a-z0-9-]+)", name or "")
    if m is None:
        return None
    return m.group(1), m.group(2), m.group(3)


def is_plan_name_conformant(
    name: str, expected_type: str = "ipd", require_id6: bool = False
) -> bool:
    """THE filename-conformance rule `aw ipd lint` (`IPD-N001`) and `aw check` apply.

    True for a CLOSED-facet clustered name whose facet (if any) equals ``expected_type``, or, unless
    ``require_id6``, for a legacy ``YYYYMMDD-HHMM-NN-<slug>`` name (its facet is not type-checked,
    which is the compatibility rule this check always had)."""

    if is_clustered_conformant(name, expected_type=expected_type):
        return True
    if _CLUSTERED_RE.match(name) is not None or require_id6:
        return False
    return is_legacy_timestamp_conformant(name)


def parse_uniform_permissive(name: str):
    """Return the ``re.Match`` for the PERMISSIVE uniform form (open facet), or ``None``.

    Used ONLY by the rename builder to preserve the pre-refactor acceptance of an arbitrary facet.
    The match exposes ``date``, ``set``, ``nn``, ``id6``, ``slug``, ``facet``.
    """

    return _UNIFORM_RE.match(name)


def is_clustered_conformant(name: str, expected_type: str = "ipd") -> bool:
    """True iff ``name`` is a valid CLOSED-facet clustered name whose facet (if present) equals
    ``expected_type`` (a bare ``.md`` is conformant for any type; a wrong/typo facet is not)."""

    m = _CLUSTERED_RE.match(name)
    if m is None:
        return False
    facet = m.groupdict().get("type")
    return facet is None or facet == expected_type


class AttributedName(NamedTuple):
    date: str
    set: str
    nn: str
    id6: str
    slug: str
    ace: Optional[str] = None
    model: Optional[str] = None
    type: Optional[str] = None

    def __getitem__(self, key: Any) -> Any:
        if isinstance(key, str):
            if hasattr(self, key):
                return getattr(self, key)
            raise KeyError(key)
        return tuple.__getitem__(self, key)

    def get(self, key: str, default: Any = None) -> Any:
        return getattr(self, key, default)


_FACET_TOKEN_RE = re.compile(r"\A[a-z0-9-]+\Z")


def parse_attributed(name: str) -> Optional[AttributedName]:
    """Parse a D177-attributed artifact filename:
    ``YYYYMMDD-<set-id>-<NN>-<id6>-<slug>[.<ace>][.<model>].<type>.md``.

    Returns an ``AttributedName`` exposing ``date``, ``set``, ``nn``, ``id6``, ``slug``,
    optional ``ace``, optional ``model``, and ``type``. Returns ``None`` when the name
    does not conform.
    """
    clean = name.replace("\\", "/").rsplit("/", 1)[-1]
    if not clean.endswith(".md"):
        return None
    stem = clean[:-3]
    segments = stem.split(".")
    if not segments:
        return None

    m = _CORE_RE.match(segments[0])
    if m is None:
        return None

    date = m.group("date")
    set_id = m.group("set")
    nn = m.group("nn")
    id6 = m.group("id6")
    slug = m.group("slug")

    facets = segments[1:]
    for f in facets:
        if not _FACET_TOKEN_RE.match(f):
            return None

    if len(facets) == 0:
        return AttributedName(date, set_id, nn, id6, slug, None, None, None)
    elif len(facets) == 1:
        return AttributedName(date, set_id, nn, id6, slug, None, None, facets[0])
    elif len(facets) == 2:
        return AttributedName(date, set_id, nn, id6, slug, None, facets[0], facets[1])
    elif len(facets) == 3:
        if facets[0] not in ACES:
            return None
        return AttributedName(
            date, set_id, nn, id6, slug, facets[0], facets[1], facets[2]
        )
    else:
        return None


# --------------------------------------------------------------------------------------
# Mnemonic <setid> validation, deterministic derivation, and grandfathering (spec 76yeh-wib20 R2)
# --------------------------------------------------------------------------------------

#: Letter-first mnemonic set ID grammar (spec `76yeh-wib20` R2.1): starts with a lowercase ASCII
#: letter and contains only lowercase ASCII letters, ASCII digits, and single internal hyphens.
#: Single-character letter-first set IDs (such as `"s"`) remain valid.
MNEMONIC_SETID_RE = re.compile(r"\A[a-z](?:[a-z0-9]|-(?=[a-z0-9]))*\Z", re.ASCII)

#: Strict ASCII kebab-case set ID grammar (digits or letters allowed at position 0), used to
#: reject unsafe or non-kebab strings before checking legacy pre-cutover grandfathering.
_LEGACY_KEBAB_SETID_RE = re.compile(r"\A[a-z0-9]+(?:-[a-z0-9]+)*\Z", re.ASCII)

#: Compact (`YYYYMMDD`) or ISO (`YYYY-MM-DD`) date parser for pure cutover comparison.
_COMPACT_OR_ISO_DATE_RE = re.compile(
    r"\A(?:(\d{4})(\d{2})(\d{2})|(\d{4})-(\d{2})-(\d{2}))\Z",
    re.ASCII,
)

_LEADING_NON_LETTER_RE = re.compile(r"\A[^a-z]+", re.ASCII)


def _normalize_compact_date(value: Optional[str]) -> Optional[str]:
    """Normalize an ISO ``YYYY-MM-DD`` or compact ``YYYYMMDD`` date string to ``YYYYMMDD``."""

    if not isinstance(value, str):
        return None
    m = _COMPACT_OR_ISO_DATE_RE.match(value.strip())
    if m is None:
        return None
    if m.group(1) is not None:
        return f"{m.group(1)}{m.group(2)}{m.group(3)}"
    return f"{m.group(4)}{m.group(5)}{m.group(6)}"


def is_valid_mnemonic_set_id(set_id: str) -> bool:
    """Return True iff ``set_id`` satisfies letter-first mnemonic syntax and is not an ``id10``."""

    return (
        isinstance(set_id, str)
        and bool(MNEMONIC_SETID_RE.match(set_id))
        and not _core.is_valid_id10(set_id)
    )


def validate_mnemonic_set_id(
    set_id: str,
    *,
    own_id: Optional[str] = None,
    existing_artifact_ids: Optional[Iterable[str]] = None,
    warn_len: int = 14,
    max_len: int = 24,
    verb: str = "",
) -> Tuple[Optional[str], Optional[str]]:
    """Validate a candidate mnemonic ``<setid>`` without stripping whitespace.

    Returns ``(error, warning)``. Any invalid syntax (including leading or trailing whitespace,
    newlines, uppercase, digit-leading, leading/trailing/doubled hyphens, non-ASCII, or control
    characters), ``id10`` shape, equality with ``own_id``, membership in ``existing_artifact_ids``,
    or length over ``max_len`` returns ``(error, None)``. A valid mnemonic whose length satisfies
    ``warn_len < len(set_id) <= max_len`` returns ``(None, warning)``. Otherwise returns
    ``(None, None)``.
    """

    prefix = f"{verb}: " if verb else ""

    if not isinstance(set_id, str):
        return (
            f"{prefix}--set must be a lowercase letter-first mnemonic string",
            None,
        )

    if _core.is_valid_id10(set_id):
        return (
            f"{prefix}--set {set_id!r} matches the id10 artifact id format; "
            "choose a letter-first mnemonic set id",
            None,
        )

    if not MNEMONIC_SETID_RE.match(set_id):
        return (
            f"{prefix}--set {set_id!r} must start with a lowercase ASCII letter "
            "and contain only lowercase ASCII letters, digits, and single internal hyphens",
            None,
        )

    if own_id is not None and isinstance(own_id, str) and own_id:
        own_norm = _core.normalize_artifact_id_lookup(own_id) or own_id.lower()
        if set_id == own_norm:
            return (
                f"{prefix}--set {set_id!r} cannot equal the artifact's own id; "
                "choose a letter-first mnemonic set id",
                None,
            )

    if existing_artifact_ids is not None:
        existing_norm = set()
        for item in existing_artifact_ids:
            if isinstance(item, str) and item:
                existing_norm.add(item.lower())
                norm_item = _core.normalize_artifact_id_lookup(item)
                if norm_item:
                    existing_norm.add(norm_item)
        if set_id in existing_norm:
            return (
                f"{prefix}--set {set_id!r} collides with an existing repository artifact id; "
                "choose a letter-first mnemonic set id",
                None,
            )

    length = len(set_id)
    if length > max_len:
        return (
            f"{prefix}--set {set_id!r} is {length} characters, over the "
            f"{max_len}-character maximum for a setid "
            f"(<= {warn_len} is strongly preferred); choose a shorter Set id",
            None,
        )
    if length > warn_len:
        return (
            None,
            f"{prefix}--set {set_id!r} is {length} characters; a setid of "
            f"<= {warn_len} characters is strongly preferred "
            f"(over {max_len} is refused)",
        )
    return None, None


def derive_mnemonic_set_id(
    slug_or_title: str,
    *,
    max_len: int = 14,
    default: str = "set",
    forbidden_ids: Optional[Iterable[str]] = None,
) -> str:
    """Deterministically derive a letter-first mnemonic ``<setid>`` (2 to ``max_len`` chars).

    Normalizes ``slug_or_title`` with ``artifact_core.kebab``, strips leading non-``[a-z]``
    characters, fits within ``max_len`` preferring whole hyphen-separated words when the leading
    word fits, falls back to ``default`` whenever fewer than 2 characters remain, and disambiguates
    collisions against ``forbidden_ids`` or ``is_valid_id10`` with ``-1``, ``-2``, ... while
    keeping the final result ``<= max_len`` and compliant with ``MNEMONIC_SETID_RE``.
    """

    if isinstance(max_len, bool) or max_len < 1:
        raise ValueError(f"max_len must be >= 1, got {max_len!r}")

    fallback = _LEADING_NON_LETTER_RE.sub("", _core.kebab(default or ""))
    fallback = fallback[:max_len].rstrip("-")
    if len(fallback) < min(2, max_len) or not MNEMONIC_SETID_RE.match(fallback):
        fallback = "set"[:max_len]

    kebab_val = _core.kebab(slug_or_title or "")
    cleaned = _LEADING_NON_LETTER_RE.sub("", kebab_val)
    if len(cleaned) > max_len:
        parts = [p for p in cleaned.split("-") if p]
        if parts and len(parts[0]) <= max_len:
            acc = parts[0]
            for part in parts[1:]:
                next_acc = f"{acc}-{part}"
                if len(next_acc) <= max_len:
                    acc = next_acc
                else:
                    break
            if len(acc) >= min(2, max_len):
                cleaned = acc
            else:
                cleaned = cleaned[:max_len].rstrip("-")
        else:
            cleaned = cleaned[:max_len].rstrip("-")
    else:
        cleaned = cleaned.rstrip("-")

    if len(cleaned) < 2 or not MNEMONIC_SETID_RE.match(cleaned):
        base = fallback
    else:
        base = cleaned

    forbidden = set()
    if forbidden_ids is not None:
        for item in forbidden_ids:
            if isinstance(item, str) and item:
                forbidden.add(item.lower())
                norm_item = _core.normalize_artifact_id_lookup(item)
                if norm_item:
                    forbidden.add(norm_item)

    def _acceptable(tok: str) -> bool:
        return (
            bool(tok)
            and len(tok) <= max_len
            and bool(MNEMONIC_SETID_RE.match(tok))
            and not _core.is_valid_id10(tok)
            and tok not in forbidden
        )

    if _acceptable(base):
        return base

    n = 1
    while True:
        suffix = f"-{n}"
        keep = max_len - len(suffix)
        if keep < 1:
            raise ValueError(
                f"cannot derive non-colliding mnemonic set id within max_len={max_len}"
            )
        head = base[:keep].rstrip("-")
        if not head or not head[0].isascii() or not head[0].isalpha():
            head = fallback[:keep].rstrip("-") or "s"
        candidate = f"{head}{suffix}"
        if _acceptable(candidate):
            return candidate
        n += 1


def is_grandfathered_legacy_setid(
    set_id: str,
    artifact_date: Optional[str],
    cutover_date: Optional[str],
) -> bool:
    """Return True iff ``set_id`` is a pre-cutover grandfathered legacy or digit-leading set ID.

    Rejects non-kebab or unsafe strings as False regardless of dates. Normalizes ISO
    (``YYYY-MM-DD``) and compact (``YYYYMMDD``) dates to 8-digit ``YYYYMMDD``, fails open (True)
    when ``cutover_date`` is None/unparseable or ``artifact_date`` is None/unparseable, and returns
    True when ``artifact_date < cutover_date`` for legacy six-character ID-shaped
    (``is_valid_id6``) or digit-leading kebab ``<setid>`` values (spec ``76yeh-wib20`` R2.6).
    """

    if not isinstance(set_id, str) or not _LEGACY_KEBAB_SETID_RE.match(set_id):
        return False
    if not (_core.is_valid_id6(set_id) or set_id[0].isdigit()):
        return False
    cutover_norm = _normalize_compact_date(cutover_date)
    if cutover_norm is None:
        return True
    artifact_norm = _normalize_compact_date(artifact_date)
    if artifact_norm is None:
        return True
    return artifact_norm < cutover_norm
