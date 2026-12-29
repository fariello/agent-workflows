"""Canonical research-artifact contract: the single source of truth for research naming and metadata.

This module OWNS the machine-checkable contract for `.agents/docs/research/` defined by the
specification ``.agents/docs/specs/20260730-agentsorg-01-30dir-bok93-agents-artifact-organization.spec.md`` (Set
``research-org`` Order 01). The create tool (Order 02), the rename/refs tool (Order 04), the index
generator (Order 03), the archival tool (Order 05), the migration (Order 06), and the scaffold
(Order 07) all import from THIS module so the contract cannot fork or drift.

Scope (Order 01): definitions + validation/parse/format helpers. The model vocabulary
is loaded through model_vocab (data-driven with package default); other helpers remain pure.
It is stdlib-only (zero runtime dependencies, D46) and Python 3.9 compatible.

It resolves the spec's open questions with the reviewed leans:

* OQ5 -> ``<id6>`` is 6 characters of base36 lowercase (``[0-9a-z]``), collision-checked by the tool.
* OQ4 -> the leading ``YYYYMMDD`` in the name is the SET date; each file also records its own
  ``created`` date in frontmatter.
* OQ6 -> hot states (``todo``/``active``) live at the ``research/`` root; ``reference`` and
  ``archive`` live in weekly ``YYYYMM-Www`` shards.
* OQ1 -> the ``<kind>`` vocabulary is corpus-derived (below) with a documented extension mechanism.
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Dict, FrozenSet, List, NamedTuple, Optional, Tuple, Union

from agent_workflows import artifact_core as _core
from agent_workflows import artifact_naming as _naming
from agent_workflows import model_vocab as _mv

# --------------------------------------------------------------------------------------
# Identity: the stable, greppable ``<id6>`` (spec 4.1 / OQ5).
# The id6 primitive is defined ONCE in ``artifact_core`` (plans-adopter Order 01) and re-exported
# here so research's public API (``R.is_valid_id6`` etc.) is unchanged.
# --------------------------------------------------------------------------------------

ID6_ALPHABET = _core.ID6_ALPHABET
ID6_LENGTH = _core.ID6_LENGTH
ID6_RE = _core.ID6_RE
ID6_WORD_RE = _core.ID6_WORD_RE
is_valid_id6 = _core.is_valid_id6
iter_id6_in_text = _core.iter_id6_in_text


# A CITATION of a research id, as opposed to any 6-char word. Two accepted forms (spec 6 / 4.2):
#   1. the explicit ``RSCH-<id6>`` handle;
#   2. a full research-filename reference that PARSES as a valid new-grammar research name.
# This precision avoids treating ordinary 6-letter English words ("design", "prompt") AND old-style
# pre-migration filenames (which do not parse under the new grammar) as citations.
_CITE_RSCH_RE = re.compile(
    rf"(?<!\w)RSCH-({_core.ARTIFACT_ID_PATTERN})(?!\w)", re.ASCII
)
# A candidate research-filename token to test with parse_name (a conservative superset).
_CITE_FILENAME_TOKEN_RE = re.compile(r"\d{8}-[a-z0-9.\-]+\.md")

# Illustrative/example id6 tokens that appear inside documentation and IPD test-evidence prose
# (e.g. a doc that shows "the id regex matches `k7m2xq` in `...-k7m2xq-...md`"). These are examples
# demonstrating the grammar, NOT references to a real research doc, so the dangling-citation
# detector must not flag them. Add a token here (with a one-line justification) when a doc needs a
# stable example id6 that will never resolve to a real file.
EXAMPLE_ID6S: FrozenSet[str] = frozenset(
    (
        "k7m2xq",  # research-naming contract IPD (executed): id-regex + name-parse test evidence
        "ab12cd",  # research-naming contract IPD (executed): singleton no-model example name
        "dang01",  # metastore Order 229 IPD 33wof-bop69 (executed): V-02 tmp-repo fixture evidence
    )
)


# Non-research record tree names and disposition buckets that disqualify a path-prefixed
# filename token from being treated as a research citation (e.g. `.aw/records/roadmaps/...roadmap.md`).
_NON_RESEARCH_RECORD_DIRS: FrozenSet[str] = frozenset(
    (
        "roadmaps",
        "plans",
        "specs",
        "backlog",
        "prompts",
        "reviews",
        "releases",
        "walkthroughs",
        "pending",
        "executed",
        "superseded",
        "not-executed",
        "reusable",
        "open",
        "done",
        "graduated",
        "draft",
        "to-review",
        "reviewed",
        "approved",
        "implementing",
        "implemented",
    )
)
_PATH_PREFIX_DELIMS: FrozenSet[str] = frozenset(" \t\r\n`()\"'[]<>,;:=")


def iter_id6_citations(text: str) -> List[str]:
    """Return every research-id CITATION in ``text`` (``RSCH-<id6>`` or a valid research-name ref).

    Unlike ``iter_id6_in_text`` this does NOT match bare 6-letter words, and a filename token counts
    only if it PARSES as a valid new-grammar research name (so old-style pre-migration names and
    prose do not produce false positives). Filename tokens preceded by a path pointing into a
    non-research record tree (such as ``roadmaps/`` or ``plans/executed/``) are skipped. Known
    illustrative example tokens (``EXAMPLE_ID6S``) are excluded so documentation/IPD examples are
    not mistaken for citations.
    """

    if "RSCH-" not in text and not _RESEARCH_KIND_IN_TEXT_RE.search(text):
        return []

    out = list(_CITE_RSCH_RE.findall(text))
    for match in _CITE_FILENAME_TOKEN_RE.finditer(text):
        start = match.start()
        idx = start
        while idx > 0 and text[idx - 1] not in _PATH_PREFIX_DELIMS:
            idx -= 1
        prefix = text[idx:start].replace("\\", "/")
        if prefix.endswith("/"):
            segments = [seg for seg in prefix.split("/") if seg]
            if any(seg in _NON_RESEARCH_RECORD_DIRS for seg in segments):
                continue
        parsed, _err = parse_name(match.group(0))
        if parsed is not None:
            out.append(parsed.id6)
    return [tok for tok in out if tok not in EXAMPLE_ID6S]


# --------------------------------------------------------------------------------------
# Enumerated vocabularies (spec 5.4 / OQ1), grounded in the corpus survey.
# --------------------------------------------------------------------------------------

# ``<model>`` authorship facet. ``reconciliation`` denotes a synthesis with no single author.
#
# THE TOKEN IDENTIFIES A MODEL *PLUS ITS REASONING EFFORT*, because effort materially changes the
# output and a comparison set exists precisely to hold two such outputs side by side. The original
# vocabulary encoded effort for the gpt56 family ONLY (`gpt56medium`/`gpt56high`) and offered no
# equivalent for Sonnet or Gemini, so a genuine `sonnet5` high-effort report could not be named. The
# effort suffix is therefore GENERALIZED here rather than kept as a gpt56 special case.
#
# EXTENSION MECHANISM: the model vocabulary is open and data-driven (spec 5.4, plan 59gar-sov59).
# The package default is defined in agent_workflows/data/research-models.toml; repository overrides
# live at .aw/config/research-models.toml (managed via `aw research add-model <token>`).
#
# A NEW MODEL IS NOT A SPELLING VARIANT. `gemini38flash` is a DIFFERENT model from `gemini36flash`,
# so it is added as its own token and deliberately NOT normalized onto the 3.6 spelling; the closest
# -match hint the validator prints ("did you mean gemini31pro?") is string proximity, not a claim
# about model identity, and collapsing them would file a report under a model that did not write it.
_DEFAULT_MODELS, _DEFAULT_MODEL_NORMALIZATIONS = _mv.load(None)
MODELS: FrozenSet[str] = _DEFAULT_MODELS
MODEL_NORMALIZATIONS: Dict[str, str] = _DEFAULT_MODEL_NORMALIZATIONS

# Decision D177 closed Agent Coding Environment (ACE) facet list, re-exported from artifact_naming.
ACES: Tuple[str, ...] = _naming.ACES

# ``<kind>`` is MANDATORY and drawn from this corpus-derived closed-ish set. New kinds are added
# HERE (the extension mechanism): append to KINDS with a one-line justification in review.
KINDS: FrozenSet[str] = frozenset(
    (
        "research-prompt",
        "research-report",
        "reconciliation-report",
        "findings",
        "requirements",
        "advisory",
        "howto",
        "concept",
        "survey",
        "source-draft",
        "reference-research",
        "assessment",
        "notes",
        "roadmap",
        # multi-part report parts
        "executive-summary",
        "test-evidence",
        "patch-proposal",
    )
)

# Kind spelling drift observed in the corpus (singular vs plural).
KIND_NORMALIZATIONS: Dict[str, str] = {
    "finding": "findings",
    "research": "research-report",
    "requirement": "requirements",
}

_RESEARCH_KIND_IN_TEXT_RE = re.compile(
    r"\.(?:"
    + "|".join(re.escape(k) for k in (KINDS | set(KIND_NORMALIZATIONS.keys())))
    + r")\.md"
)

# States (spec 4.5) and outcomes.
# rstodo Order 28fuq-tuh32 (graduated from backlog 85roy-may91): the hot not-yet-worked state was renamed
# `intake` -> `todo` (a name that says "you still need to do this"). `todo` is now the CANONICAL
# token; the legacy `intake` is accepted purely through STATUS_NORMALIZATIONS below (it is NOT a
# member of STATUSES) so every read site that normalizes still classifies an unmigrated doc, while
# the scoped grep for a live `intake` status VALUE finds only the single alias-table entry.
STATUSES: FrozenSet[str] = frozenset(("todo", "active", "reference", "archive"))
HOT_STATUSES: FrozenSet[str] = frozenset(("todo", "active"))
SHARDED_STATUSES: FrozenSet[str] = frozenset(("reference", "archive"))
# Backward-compat status spellings (rstodo 28fuq-tuh32): the legacy `intake` reads as canonical `todo`.
# Mirrors the KIND_NORMALIZATIONS idiom; consumed by `normalize_status` and every raw-status read
# site (attention scanner, research_index band/find) so an unmigrated `intake` doc behaves exactly
# as a `todo` doc through the migration window (orchestrator OQ-01: kept through migration + one
# release, then droppable).
STATUS_NORMALIZATIONS: Dict[str, str] = {"intake": "todo"}
OUTCOMES: FrozenSet[str] = frozenset(
    ("adopted", "rejected", "informational", "none-yet")
)
PIPELINE_POSITIONS: FrozenSet[str] = frozenset(("unrun", "partial", "synthesized"))
SYNTHESIS_KINDS: FrozenSet[str] = frozenset(("reconciliation-report", "findings"))


def _closest(token: str, vocab: FrozenSet[str]) -> Optional[str]:
    """A cheap closest-match suggestion for an unknown token (prefix/substring, then edit-ish).

    Deterministic and dependency-free: exact-after-normalization is handled by the callers; this
    only produces a hint. Returns the single best candidate or ``None``.
    """

    t = token.lower()
    # Prefer a candidate that shares the longest common prefix, tie-broken alphabetically.
    best: Optional[str] = None
    best_score = 0
    for cand in sorted(vocab):
        # common prefix length
        n = 0
        for a, b in zip(t, cand):
            if a == b:
                n += 1
            else:
                break
        # substring bonus
        score = n + (2 if t in cand or cand in t else 0)
        if score > best_score:
            best_score = score
            best = cand
    return best if best_score > 0 else None


class VocabResult(NamedTuple):
    """Outcome of validating/normalizing a vocabulary token."""

    ok: bool
    value: Optional[str]  # the normalized canonical value when ok
    suggestion: Optional[str]  # a closest-match hint when not ok
    message: str
    recognized: bool = True


_MODEL_SYNTAX_RE = re.compile(r"^[a-z0-9-]+$")


def normalize_model(
    token: str,
    *,
    repo_root: Optional[Union[str, Path]] = None,
) -> VocabResult:
    """Validate/normalize a ``<model>`` token against models (+ normalizations).

    Tokens are validated against an open, data-driven vocabulary loaded via
    :mod:`agent_workflows.model_vocab`. Canonical known tokens return
    ``ok=True, recognized=True``. Well-formed unrecognized tokens matching
    ``[a-z0-9-]+`` return ``ok=True, recognized=False`` with a teaching message.
    Malformed tokens (empty, whitespace, dot, underscore, uppercase after strip)
    are rejected with ``ok=False, recognized=False``.
    """
    raw = token.strip().lower()
    if not raw or not _MODEL_SYNTAX_RE.match(raw):
        return VocabResult(
            False,
            None,
            None,
            f"malformed model token '{token}'; must match [a-z0-9-]+",
            recognized=False,
        )

    models, normalizations = _mv.load(repo_root)
    canon = normalizations.get(raw, raw)
    if canon in models:
        return VocabResult(True, canon, None, "ok", recognized=True)

    sugg = _closest(canon, models)
    hint = f" (spelling check: did you mean '{sugg}'?)" if sugg else ""
    return VocabResult(
        True,
        canon,
        sugg,
        f"unknown model '{canon}'; bless with 'aw research add-model {canon}'{hint}",
        recognized=False,
    )


def normalize_kind(token: str) -> VocabResult:
    """Validate/normalize a ``<kind>`` token against KINDS (+ KIND_NORMALIZATIONS)."""

    raw = token.strip().lower()
    canon = KIND_NORMALIZATIONS.get(raw, raw)
    if canon in KINDS:
        return VocabResult(True, canon, None, "ok")
    sugg = _closest(raw, KINDS)
    hint = f"; did you mean '{sugg}'?" if sugg else ""
    return VocabResult(False, None, sugg, f"unknown kind '{token}'{hint}")


def normalize_status(token: str) -> VocabResult:
    """Validate/normalize a ``status`` token against STATUSES (+ STATUS_NORMALIZATIONS).

    rstodo 28fuq-tuh32: maps the legacy `intake` spelling to canonical `todo`. Read sites that consume the
    RAW frontmatter status (the attention scanner, the research_index hot band + find filter) call
    ``normalize_status(raw).value`` BEFORE any map/compare/band selection, so an unmigrated `intake`
    doc classifies exactly as `todo` (behavior-preserving migration window)."""

    raw = token.strip().lower()
    canon = STATUS_NORMALIZATIONS.get(raw, raw)
    if canon in STATUSES:
        return VocabResult(True, canon, None, "ok")
    sugg = _closest(raw, STATUSES)
    hint = f"; did you mean '{sugg}'?" if sugg else ""
    return VocabResult(False, None, sugg, f"unknown status '{token}'{hint}")


# --------------------------------------------------------------------------------------
# Slug + set-id kebab normalization (re-exported from the shared core)
# --------------------------------------------------------------------------------------

kebab = _core.kebab


# --------------------------------------------------------------------------------------
# Filename grammar (spec 4.2, D177 / 37jip-mej96 R-90):
# YYYYMMDD-<set-id>-<NN>-<id6>-<slug>[.<ace>][.<model>].<kind>.md
# --------------------------------------------------------------------------------------

# The stem is split on ``.`` into: <core>[.<ace>][.<model>].<kind>. The core is
# ``YYYYMMDD-<set-id>-<NN>-<id6>-<slug>``. The clustered CORE regex is defined ONCE in the naming
# authority (IPD 48foh-kop83) and re-exported here; research's `[.<ace>][.<model>].<kind>` facet
# assembly stays in this module (research is a type WITH extra facets, not the plans grammar).
_CORE_RE = _naming._CORE_RE

# Weekly shard directory grammar (spec 4.9): YYYYMM-Www (e.g. 202607-W30). Re-exported from core.
SHARD_DIR_RE = _core.SHARD_DIR_RE


class ResearchName(NamedTuple):
    """A parsed research filename."""

    date: str  # YYYYMMDD (the SET date)
    set_id: str
    order: str  # NN, two or three digits
    id6: str
    slug: str
    model: Optional[str]  # optional authorship facet
    kind: str
    ace: Optional[str] = None  # optional D177 ACE facet (only valid when model is set)


class NameError_(NamedTuple):
    """A structured filename-parse error."""

    message: str


def format_name(name: ResearchName) -> str:
    """Assemble a filename string from a ResearchName (inverse of ``parse_name``)."""

    ace_part = ""
    if name.ace:
        if name.ace not in ACES:
            raise ValueError(f"unknown ace {name.ace!r}; must be one of {list(ACES)}")
        if not name.model:
            raise ValueError(
                "cannot format research name with ace set and no model "
                "(a single middle facet parses as <model>, never <ace>)"
            )
        ace_part = f".{name.ace}"
    model_part = f".{name.model}" if name.model else ""
    return (
        f"{name.date}-{name.set_id}-{name.order}-{name.id6}-{name.slug}"
        f"{ace_part}{model_part}.{name.kind}.md"
    )


def parse_name(
    filename: str,
    *,
    repo_root: Optional[Union[str, Path]] = None,
) -> Tuple[Optional[ResearchName], Optional[NameError_]]:
    """Parse a research filename into a ResearchName, or return a structured error.

    Grammar: ``YYYYMMDD-<set-id>-<NN>-<id6>-<slug>[.<ace>][.<model>].<kind>.md``. Returns
    ``(ResearchName, None)`` on success or ``(None, NameError_)`` on failure.
    """

    if not filename.endswith(".md"):
        return None, NameError_("filename must end in '.md'")
    stem = filename[: -len(".md")]
    parts = stem.split(".")
    # parts[0] is the core; the last dotted segment is the kind; optional middle segments are
    # [.<model>] (3 segments) or [.<ace>.<model>] (4 segments).
    if len(parts) < 2:
        return None, NameError_("name must include a '.<kind>' suffix before '.md'")
    core = parts[0]
    ace: Optional[str] = None
    model: Optional[str] = None
    if len(parts) == 2:
        kind = parts[1]
    elif len(parts) == 3:
        model = parts[1]
        kind = parts[2]
    elif len(parts) == 4:
        ace = parts[1]
        model = parts[2]
        kind = parts[3]
    else:
        return None, NameError_(
            "name has too many dotted segments; expected [.<ace>][.<model>].<kind>"
        )

    m = _CORE_RE.match(core)
    if not m:
        return None, NameError_(
            f"core must be 'YYYYMMDD-<set-id>-<NN>-<id6>-<slug>' (got '{core}')"
        )

    kind_res = normalize_kind(kind)
    if not kind_res.ok:
        return None, NameError_(kind_res.message)
    if ace is not None and ace not in ACES:
        return None, NameError_(f"unknown ace '{ace}'; must be one of {list(ACES)}")
    if model is not None:
        model_res = normalize_model(model, repo_root=repo_root)
        if not model_res.ok:
            return None, NameError_(model_res.message)
        model = model_res.value

    return (
        ResearchName(
            date=m.group("date"),
            set_id=m.group("set"),
            order=m.group("nn"),
            id6=m.group("id6"),
            slug=m.group("slug"),
            model=model,
            kind=kind_res.value or kind,
            ace=ace,
        ),
        None,
    )


# --------------------------------------------------------------------------------------
# Directory layout (spec 4.9 / OQ6)
# --------------------------------------------------------------------------------------

RESEARCH_ROOT = ".agents/docs/research"
REFERENCE_DIR = "reference"
ARCHIVE_DIR = "archive"


def resolve_research_root(repo_root) -> Path:
    """Resolve the physical research root, layout-aware (IPD awretrofit Order 01 + Order 07 flatten).

    Prefers the migrated FLAT ``.aw/records/research`` (via ``resolve_record_path``; the docs/ nesting
    was removed in Order 07, spec 20260817-35goj-giy58-01); falls back to the legacy ``.agents/docs/research``
    (which keeps its docs/ nesting) only when the resolved dir is absent AND the legacy dir exists.
    Mirrors ``research_index._roots`` so every research verb (new/refs/archive) shares one resolution.
    """

    repo_root = Path(repo_root)
    from agent_workflows.record_producers import resolve_record_path
    from agent_workflows.project_context import (
        project_records_dir,
        has_stored_records_placement,
    )

    modern_root = project_records_dir(repo_root) / "research"
    if has_stored_records_placement(repo_root):
        res_root = modern_root
    else:
        try:
            res_root = resolve_record_path("research", target_repo=str(repo_root))
        except Exception:
            res_root = modern_root
    if not res_root.is_dir() and (repo_root / ".agents" / "docs" / "research").is_dir():
        res_root = repo_root / ".agents" / "docs" / "research"
    elif not res_root.is_dir() and modern_root.is_dir():
        res_root = modern_root
    return res_root


# Shard date math is defined once in the shared core; re-exported here for research's API.
shard_dirname = _core.shard_dirname
is_valid_shard_dirname = _core.is_valid_shard_dirname
shard_for_date = _core.shard_for_date

# --------------------------------------------------------------------------------------
# Companion directory convention (IPD 33juw-zon88, Set rescomp)
# --------------------------------------------------------------------------------------

COMPANION_SUFFIX = ".data"


def companion_dir_for(doc_path: Union[str, Path]) -> Path:
    """Return the sibling companion directory Path for the research document at ``doc_path``."""
    p = Path(doc_path)
    stem = p.name[:-3] if p.name.endswith(".md") else p.name
    return p.parent / f"{stem}{COMPANION_SUFFIX}"


def companion_owner_stem(
    path: Union[str, Path],
    research_root: Optional[Union[str, Path]] = None,
) -> Optional[str]:
    """Return the owning doc stem when ``path`` is a companion directory or lies inside one.

    Matches any path component ending in ``.data`` whose stem parses with ``parse_name(stem + ".md")``.
    When ``research_root`` is given and ``path`` is absolute, confines the check to paths under
    ``research_root``.
    """
    p = Path(path)
    rel = p
    if research_root is not None:
        rr = Path(research_root)
        lex_rel: Optional[Path]
        try:
            lex_rel = p.relative_to(rr)
        except ValueError:
            lex_rel = None
        use_lexical = False
        if lex_rel is not None and ".." not in lex_rel.parts:
            cur = rr
            has_symlink = False
            for part in lex_rel.parts:
                cur = cur / part
                if os.path.islink(cur):
                    has_symlink = True
                    break
            if not has_symlink:
                rel = lex_rel
                use_lexical = True
        if not use_lexical:
            try:
                rel = p.resolve().relative_to(rr.resolve())
            except ValueError:
                if lex_rel is not None or (p.is_absolute() and rr.is_absolute()):
                    return None
                rel = p
            except OSError:
                if lex_rel is not None:
                    rel = lex_rel
                else:
                    if p.is_absolute() and rr.is_absolute():
                        return None
                    rel = p

    for part in rel.parts:
        if part.endswith(COMPANION_SUFFIX):
            candidate_stem = part[: -len(COMPANION_SUFFIX)]
            parsed, _err = parse_name(candidate_stem + ".md")
            if parsed is not None:
                return candidate_stem
    return None


# --------------------------------------------------------------------------------------
# Frontmatter schema (spec 5.8)
# --------------------------------------------------------------------------------------

# Fields REQUIRED in a research doc's frontmatter, in canonical order.
FRONTMATTER_FIELDS: Tuple[str, ...] = (
    "id",
    "created",
    "set",
    "order",
    "topic",
    "model",
    "kind",
    "status",
    "outcome",
    "summary",
    "consumed-by",
)

_CREATED_RE = re.compile(r"\A\d{8}\Z")  # YYYYMMDD
_ORDER_RE = re.compile(
    r"\A\d{2,3}\Z"
)  # NN: two or three digits (artifact_naming ORDER WIDTH)


class FrontmatterError(NamedTuple):
    """A structured frontmatter validation error (field + message)."""

    field: str
    message: str


def validate_frontmatter(
    data: Dict[str, object],
    *,
    repo_root: Optional[Union[str, Path]] = None,
) -> List[FrontmatterError]:
    """Validate a research frontmatter mapping against the schema; return structured errors.

    ``data`` is the already-parsed mapping (the caller owns YAML/text parsing so this module stays
    pure and dependency-free). An empty list means the block is valid.
    """

    errors: List[FrontmatterError] = []

    # Presence
    for field in FRONTMATTER_FIELDS:
        if field == "status" and data.get("kind") == "research-prompt":
            continue
        if field not in data:
            errors.append(FrontmatterError(field, f"missing required field '{field}'"))

    # id
    if "id" in data:
        val = data["id"]
        if not isinstance(val, str) or not _core.is_valid_artifact_id(val):
            errors.append(
                FrontmatterError(
                    "id",
                    "id must be a legacy 6-char base36-lowercase id or a "
                    "MNCuVCu-CuVCuMN id such as 43bim-tox82",
                )
            )
    # created
    if "created" in data:
        val = data["created"]
        if not isinstance(val, str) or not _CREATED_RE.match(val):
            errors.append(FrontmatterError("created", "created must be YYYYMMDD"))
    # order
    if "order" in data:
        val = data["order"]
        if not isinstance(val, str) or not _ORDER_RE.match(val):
            errors.append(
                FrontmatterError(
                    "order", "order must be a two- or three-digit string NN"
                )
            )
    # topic
    if "topic" in data and not isinstance(data["topic"], list):
        errors.append(FrontmatterError("topic", "topic must be a list"))
    # model (optional value but the KEY is required; may be a single model or 'reconciliation')
    if "model" in data:
        val = data["model"]
        if val not in (None, "") and isinstance(val, str):
            res = normalize_model(val, repo_root=repo_root)
            if not res.ok:
                errors.append(FrontmatterError("model", res.message))
    # kind
    if "kind" in data:
        val = data["kind"]
        if not isinstance(val, str):
            errors.append(FrontmatterError("kind", "kind must be a string"))
        else:
            res = normalize_kind(val)
            if not res.ok:
                errors.append(FrontmatterError("kind", res.message))
    # status - accept the canonical STATUSES OR a value that normalizes through
    # STATUS_NORMALIZATIONS (rstodo 28fuq-tuh32: a legacy `intake` doc is accepted as `todo`, not rejected).
    # Prompts carry NO hot status (todo/active); cold shelf statuses (reference/archive) are accepted.
    if "status" in data:
        val = data["status"]
        if data.get("kind") == "research-prompt":
            if val in (None, ""):
                pass
            else:
                norm = normalize_status(str(val))
                if norm.ok and norm.value in HOT_STATUSES:
                    errors.append(
                        FrontmatterError(
                            "status",
                            "a research-prompt carries no hot status; its pipeline position is derived",
                        )
                    )
                elif not norm.ok:
                    errors.append(
                        FrontmatterError(
                            "status", f"status must be one of {sorted(STATUSES)}"
                        )
                    )
        else:
            val_ok = isinstance(val, str) and normalize_status(val).ok
            if not val_ok:
                errors.append(
                    FrontmatterError(
                        "status", f"status must be one of {sorted(STATUSES)}"
                    )
                )

    # outcome
    if "outcome" in data:
        val = data["outcome"]
        if val not in OUTCOMES:
            errors.append(
                FrontmatterError(
                    "outcome", f"outcome must be one of {sorted(OUTCOMES)}"
                )
            )
    # consumed-by
    if "consumed-by" in data and not isinstance(data["consumed-by"], list):
        errors.append(FrontmatterError("consumed-by", "consumed-by must be a list"))
    # priority (xprio Order 60yij-guw98): a recognized-but-OPTIONAL frontmatter key (NOT in
    # FRONTMATTER_FIELDS, so absence is fine and existing docs are not mass-failed). WHEN PRESENT it
    # must be in the shared backlog.PRIORITIES vocab (imported, not forked), mirroring the status/
    # outcome value checks above. `aw research index --check` and `aw check` both call this.
    if "priority" in data:
        from agent_workflows import backlog as _backlog

        val = data["priority"]
        if val not in _backlog.PRIORITIES:
            errors.append(
                FrontmatterError(
                    "priority",
                    f"priority must be one of {sorted(_backlog.PRIORITIES)}",
                )
            )
    # ace (D177 / 37jip-mej96 R-90): optional frontmatter key; when present and non-empty, must be in ACES.
    if "ace" in data:
        val = data["ace"]
        if val not in (None, ""):
            if not isinstance(val, str) or val not in ACES:
                errors.append(
                    FrontmatterError(
                        "ace",
                        f"ace must be one of {list(ACES)}",
                    )
                )

    return errors
