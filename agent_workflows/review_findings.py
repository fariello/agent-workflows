"""Typed, machine-readable plan-review findings (IPD revgate Order 01 / 57mir-sis78).

THE PROBLEM THIS SOLVES. A `/aw-plan-review` classifies every finding with a Severity
(`BLOCKER|HIGH|MEDIUM|LOW`) and a Decision (`FIXED|DEFERRED|OPEN|REPLAN`), but those classifications
have historically survived only as PROSE: one summary line appended to the reviewed plan's
`## Workflow history`, plus the session transcript. Nothing deterministic could read them, which is
measurable: `BLOCKER`, `HIGH`, `Severity`, and `Remediation Risk` each appear ZERO times in
``ipd_lint.py`` and ``check_engine.py``. A `HIGH` finding left `OPEN` was therefore invisible to
every gate, check, and report in the repo.

This module is the DATA LAYER that fixes that, and NOTHING MORE. It defines the on-disk format, and
it parses and writes it. It deliberately gates nothing and blocks nothing: enforcement is the Order
02 sibling (`12qof-dog93`), the dependency cascade is Order 03 (`98det-qay16`), and making reviewers actually
EMIT the `## Decisions` section is Order 04 (`68sif-zek41`). Landing the format on its own keeps it
verifiable in isolation.

LAYOUT. One file per reviewed artifact, FLAT under ``.aw/records/reviews/``::

    .aw/records/reviews/YYYYMMDD-<setid>-NN-<id6>-<slug>.review.md

``<id6>`` is the REVIEWED ARTIFACT's id6, not a fresh one (OQ-01, resolved during authoring). That is
the stable cross-tree join key the repo already uses for ``From-Backlog``, ``From-Spec``, and
``Item-Dependencies``, and it keeps working across a rename. The tree is FLAT on purpose: a
review does NOT move when its plan moves ``pending/`` -> ``executed/``, so ``aw ipd finalize`` stays
a single-file transaction rather than acquiring a second path to keep in sync.

THE SUBJECT IS ARTIFACT-NEUTRAL (revsweep ``63dan-juy45``, spec ``52put-kuc22`` R-01..R-05). A record names what
it reviewed with the pair ``- Subject-Id: <id6>`` plus ``- Subject-Type: <ipd|spec>``, both REQUIRED.
The former plan-bound ``- Plan-Id:`` is REPLACED, not carried alongside: this repository is pre-release
and two fields meaning one thing is the duplicate mechanism that produces divergence. The filename
grammar needed no change, because it was already neutral (see :func:`build_review_name`); only the
front-matter field and the checker's resolution were plan-bound.

ROUNDS. Plans are demonstrably re-reviewed (the corpus carries far more ``/plan-review`` history
lines than distinct reviewed plans), so one file holds repeated ``## Round <N>`` sections and
:meth:`ReviewDocument.current_findings` returns only the LAST round's rows. A gate must act on
current findings, or a `HIGH` that round 1 raised and round 2 fixed would block forever.

PARSER CONTRACT. Pure, stdlib-only, Python 3.9 compatible, and NEVER raises on malformed input: it
returns typed rows plus a list of :class:`Diagnostic`, mirroring the parse-then-diagnose split in
``ipd_lint`` (which parses open questions into plain dicts and diagnoses them in a separate pass).
A gate that crashes on a bad table is a gate that gets disabled, so a malformed row becomes a
diagnostic and the surrounding good rows still parse.
"""

from __future__ import annotations

import functools
import re
from pathlib import Path
from typing import Any, Dict, List, NamedTuple, Optional, Sequence, Tuple

from agent_workflows import artifact_naming as _naming

# --------------------------------------------------------------------------------------
# The closed vocabularies. Sourced from the plan-review workflow's own classification
# (`.aw/system/workflows/plan-review/plan-review.md`), lowercased for comparison.
# --------------------------------------------------------------------------------------

#: Finding severities, ORDERED least-to-most severe. The order IS the comparison used by
#: :func:`is_gating`, so it must stay ascending.
SEVERITIES: Tuple[str, ...] = ("low", "medium", "high", "blocker")

#: What the reviewer decided to DO about a finding.
DECISIONS: Tuple[str, ...] = ("fixed", "deferred", "open", "replan")

#: The artifact types a review record may name as its SUBJECT (revsweep `63dan-juy45`, spec `52put-kuc22`
#: R-01/R-02). A CLOSED vocabulary, declared exactly once here in the same shape as
#: :data:`SEVERITIES` and :data:`DECISIONS`, so a new reviewable type is added by amending this
#: tuple AND the checker's per-type resolution together, never by writing a novel value into a
#: record. An unrecognized value is a PARSE ERROR (:data:`D_UNKNOWN_SUBJECT_TYPE`), never a default:
#: see :func:`parse_review_text`.
SUBJECT_TYPES: Tuple[str, ...] = ("ipd", "spec")

#: Severity rank for threshold comparison (higher = more severe).
_SEVERITY_RANK: Dict[str, int] = {s: i for i, s in enumerate(SEVERITIES)}

#: The artifact-type facet a review file carries (registered in the CLOSED naming enum by E-01).
REVIEW_FACET = "review"

#: The record class the reviews tree is registered under (E-09), so callers resolve the directory
#: through `record_producers` rather than hardcoding a second path string.
REVIEW_RECORD_CLASS = "reviews"

# The findings-table columns, in order. These are exactly the columns `/aw-plan-review` already emits in
# its required final report, so a reviewer transcribes rather than re-classifies. `Evidence` is
# included because the shipped workflow table has it (steps/s7-finalize.md, "Required final report"); dropping it would lose the
# `path:line` citation that makes a finding checkable.
FINDING_COLUMNS: Tuple[str, ...] = (
    "ID",
    "Severity",
    "Scope",
    "Area",
    "Evidence",
    "Finding",
    "Remediation Risk",
    "Decision",
    "Resolution",
)

# The `## Decisions` columns (E-08): a reviewer's SELF-RESOLVED judgement calls, recorded beside the
# findings they came from. Order 04 (`68sif-zek41`) owns making reviewers populate this.
DECISION_COLUMNS: Tuple[str, ...] = (
    "ID",
    "Question",
    "Chosen",
    "Alternatives considered",
    "Basis",
    "Reversible",
)

H_FINDINGS = "Findings"
H_DECISIONS = "Decisions"

# --------------------------------------------------------------------------------------
# Diagnostics (the "never raise" half of the contract).
# --------------------------------------------------------------------------------------

D_MALFORMED_ROW = "REV-P001"
D_UNKNOWN_SEVERITY = "REV-P002"
D_UNKNOWN_DECISION = "REV-P003"
D_MISSING_META = "REV-M101"
#: `- Subject-Type:` carries a value outside the closed :data:`SUBJECT_TYPES` vocabulary.
#:
#: A separate code from :data:`D_MISSING_META` (which covers an ABSENT required field) because the two
#: are different authoring mistakes: an absent type is an incomplete record, an unknown one is a type
#: this build does not know how to resolve. Both are diagnostics rather than silent defaults, since a
#: defaulted type would send resolution at the wrong tree and make a real subject read as dangling.
D_UNKNOWN_SUBJECT_TYPE = "REV-M102"
D_NO_ROUNDS = "REV-R001"
D_DUPLICATE_ROUND = "REV-R002"
D_UNREADABLE = "REV-P004"


class Diagnostic(NamedTuple):
    """A parse/consistency complaint, tied to a 1-based line when one is known (0 otherwise).

    Mirrors ``ipd_lint.Diagnostic`` so the two surfaces render identically.
    """

    line: int
    code: str
    message: str

    def render(self, path: str) -> str:
        return f"{path}:{self.line} {self.code} {self.message}"


class Finding(NamedTuple):
    """One typed findings row.

    ``severity`` and ``decision`` are NORMALIZED to lowercase members of :data:`SEVERITIES` /
    :data:`DECISIONS` when recognized, and preserved verbatim (lowercased) when not, so an unknown
    value is visible to a caller AND reported as a diagnostic rather than silently coerced.
    """

    id: str
    severity: str
    scope: str
    area: str
    evidence: str
    finding: str
    remediation_risk: str
    decision: str
    resolution: str
    line: int = 0

    @property
    def severity_known(self) -> bool:
        return self.severity in _SEVERITY_RANK

    @property
    def decision_known(self) -> bool:
        return self.decision in DECISIONS

    @property
    def is_resolved(self) -> bool:
        """True iff the reviewer considers this finding CLOSED (`fixed`).

        `deferred`, `open`, and `replan` are all UNRESOLVED: a deferral is a deliberate decision not
        to fix, which is exactly the state Order 02 must be able to gate on.
        """
        return self.decision == "fixed"


class Decision(NamedTuple):
    """One typed `## Decisions` row: a judgement call the reviewer made on its own authority."""

    id: str
    question: str
    chosen: str
    alternatives: str
    basis: str
    reversible: str
    line: int = 0


class Round(NamedTuple):
    """One review round: its number, its findings, and its self-resolved decisions."""

    number: int
    findings: Tuple[Finding, ...]
    decisions: Tuple[Decision, ...]
    line: int = 0


class ReviewDocument(NamedTuple):
    """A parsed `.review.md`: metadata, every round in file order, and any diagnostics.

    ``subject_id`` and ``subject_type`` are the ARTIFACT-NEUTRAL subject pair: which artifact was
    reviewed, and what type it is (a member of :data:`SUBJECT_TYPES`). They replace the former
    plan-bound ``plan_id`` outright; there is deliberately no compatibility alias, because a reader
    that accepts either spelling would let a half-migrated corpus pass.

    ``subject_type`` is preserved VERBATIM (lowercased) when unrecognized, exactly as
    :attr:`Finding.severity` is, so a caller can see the bad value while the parser reports it.
    """

    subject_id: str
    subject_type: str
    reviewed_at: str
    reviewer: str
    verdict: str
    rounds: Tuple[Round, ...]
    diagnostics: Tuple[Diagnostic, ...]
    path: Optional[Path] = None

    def current_round(self) -> Optional[Round]:
        """The LAST round in the file, or None when the document has no rounds.

        "Last in file order" is the definition of current (not max-by-number), so a hand-inserted
        out-of-order round cannot silently become authoritative; a non-ascending number is reported
        as a diagnostic instead.
        """
        return self.rounds[-1] if self.rounds else None

    def current_findings(self) -> Tuple[Finding, ...]:
        """Only the CURRENT round's findings.

        This is the accessor a gate must use: a finding superseded by a later round is NOT current,
        so a `HIGH` raised in round 1 and fixed in round 2 does not block anything.
        """
        cur = self.current_round()
        return cur.findings if cur is not None else ()

    def current_decisions(self) -> Tuple[Decision, ...]:
        """Only the CURRENT round's self-resolved decisions."""
        cur = self.current_round()
        return cur.decisions if cur is not None else ()

    def unresolved_findings(self) -> Tuple[Finding, ...]:
        """Current findings the reviewer did NOT mark `fixed`."""
        return tuple(f for f in self.current_findings() if not f.is_resolved)


# --------------------------------------------------------------------------------------
# Naming.
# --------------------------------------------------------------------------------------


def build_review_name(
    *, date: str, set_id: str, order: int, subject_id6: str, slug: str
) -> str:
    """Build the clustered review filename for a reviewed artifact.

    Delegates to the single naming authority (:func:`artifact_naming.build_clustered_name`) rather
    than formatting a name here, so a review name cannot drift from the grammar every other artifact
    obeys. ``subject_id6`` is the REVIEWED ARTIFACT's id6 (the join key), not a fresh identifier; it
    may name a plan or a spec, since the grammar is artifact-neutral and the type is recorded in the
    front matter's ``- Subject-Type:``, not in the filename.
    """
    return _naming.build_clustered_name(
        date=date,
        set_id=set_id,
        order=order,
        id6=subject_id6,
        slug=slug,
        artifact_type=REVIEW_FACET,
    )


def parse_review_name(name: str) -> Optional[Dict[str, str]]:
    """Parse a review filename into its grammar parts, or None when it is not a review name.

    Returns None for a name whose facet is absent or is some other type, so a caller cannot mistake
    a plan for a review. The CLOSED facet enum means a dotted SLUG (``foo.bar``) is not mis-read as
    a facet.
    """
    m = _naming.parse_clustered(name)
    if m is None:
        return None
    parts = m.groupdict()
    if parts.get("type") != REVIEW_FACET:
        return None
    return {
        "date": parts["date"],
        "set": parts["set"],
        "nn": parts["nn"],
        "id6": parts["id6"],
        "slug": parts["slug"],
    }


def reviews_dir(repo_root) -> Path:
    """The CANONICAL WRITE destination for a repo's reviews, via the ONE record-path authority (E-09).

    Use this when creating a review. For READING, use :func:`review_dirs`, which additionally covers
    a bare/unregistered repo (see the note there).
    """
    from agent_workflows.project_context import (
        project_records_dir,
        has_stored_records_placement,
    )

    modern = project_records_dir(repo_root) / REVIEW_RECORD_CLASS
    if has_stored_records_placement(repo_root):
        return modern
    try:
        from agent_workflows import record_producers as _rp

        return _rp.resolve_record_path(REVIEW_RECORD_CLASS, target_repo=str(repo_root))
    except Exception:
        return modern


def review_dirs(repo_root) -> List[Path]:
    """Every EXISTING directory to read reviews from, most-authoritative first.

    This is the ONE definition of reviews discovery in the codebase; ``check_engine`` delegates here
    rather than re-deriving it, so the check and the writer cannot disagree about where reviews live.

    It resolves through ``record_producers.resolve_record_read_paths`` (registered by E-09) AND then
    adds the literal in-repo ``.aw/records/reviews``. That second entry is NOT a redundant hardcoded
    path: for a repo with no project context the resolver legitimately returns a HOME-COMPANION
    location (``~/.aw/projects/<repo>-<hash>/records/reviews``), so without it a bare or
    not-yet-installed repo would silently enumerate ZERO reviews and the E-06 check would be
    vacuous. ``check_engine._type_dirs`` carries the identical fallback for the identical documented
    reason ("so a bare/unregistered repo resolves").
    """
    from agent_workflows.project_context import project_records_dir

    out: List[Path] = []
    seen = set()

    def _add(p: Path) -> None:
        if not p.is_dir():
            return
        try:
            key = str(p.resolve())
        except OSError:
            return
        if key not in seen:
            seen.add(key)
            out.append(p)

    try:
        from agent_workflows import lane_containment as _lc

        staged_root = _lc.companion_staged_records_root(Path(repo_root))
        if staged_root is not None:
            _add(staged_root / REVIEW_RECORD_CLASS)
    except Exception:
        pass
    try:
        from agent_workflows import record_producers as _rp

        for p in _rp.resolve_record_read_paths(
            REVIEW_RECORD_CLASS, target_repo=str(repo_root)
        ):
            _add(Path(p))
    except Exception:
        pass
    _add(project_records_dir(repo_root) / REVIEW_RECORD_CLASS)
    return out


# --------------------------------------------------------------------------------------
# WRITE.
# --------------------------------------------------------------------------------------


def _row(cells: Sequence[str]) -> str:
    # A cell containing a raw `|` would silently split into two columns, so escape it.
    safe = [str(c).replace("|", "\\|").replace("\n", " ").strip() for c in cells]
    return "| " + " | ".join(safe) + " |"


def _table(columns: Sequence[str], rows: Sequence[Sequence[str]]) -> List[str]:
    out = [_row(columns), _row(["-" * max(3, len(c)) for c in columns])]
    out.extend(_row(r) for r in rows)
    return out


def render_review(
    *,
    subject_id: str,
    subject_type: str,
    reviewed_at: str,
    reviewer: str,
    verdict: str,
    rounds: Sequence[Round],
) -> str:
    """Render a complete `.review.md` body. Pure: builds a string, touches no disk.

    Both subject fields are REQUIRED and both are written on every record: ``- Subject-Id:`` names the
    reviewed artifact and ``- Subject-Type:`` names its type (a member of :data:`SUBJECT_TYPES`).
    An out-of-vocabulary ``subject_type`` is written as given rather than corrected here, because this
    function is pure and the parser is the one authority that judges it (and reports
    :data:`D_UNKNOWN_SUBJECT_TYPE`); silently rewriting it would hide the author's mistake.

    The H1 names the SUBJECT TYPE rather than hardcoding "Plan", so a spec review does not render a
    heading that misdescribes what was reviewed.
    """
    lines: List[str] = [
        f"# Review findings: {subject_type} {subject_id}",
        "",
        f"- Subject-Id: {subject_id}",
        f"- Subject-Type: {subject_type}",
        f"- Reviewed-At: {reviewed_at}",
        f"- Reviewer: {reviewer}",
        f"- Verdict: {verdict}",
        "",
    ]
    for rnd in rounds:
        lines.append(f"## Round {rnd.number}")
        lines.append("")
        lines.append(f"### {H_FINDINGS}")
        lines.append("")
        lines.extend(
            _table(
                FINDING_COLUMNS,
                [
                    (
                        f.id,
                        f.severity,
                        f.scope,
                        f.area,
                        f.evidence,
                        f.finding,
                        f.remediation_risk,
                        f.decision,
                        f.resolution,
                    )
                    for f in rnd.findings
                ],
            )
        )
        lines.append("")
        # The Decisions section is OPTIONAL (E-08): a review with no autonomous decisions is valid,
        # so an empty section is omitted rather than written as a header with an empty table.
        if rnd.decisions:
            lines.append(f"### {H_DECISIONS}")
            lines.append("")
            lines.extend(
                _table(
                    DECISION_COLUMNS,
                    [
                        (
                            d.id,
                            d.question,
                            d.chosen,
                            d.alternatives,
                            d.basis,
                            d.reversible,
                        )
                        for d in rnd.decisions
                    ],
                )
            )
            lines.append("")
    return "\n".join(lines).rstrip("\n") + "\n"


def write_review(path, **kwargs) -> Path:
    """Render and write a `.review.md`, creating the parent tree. Returns the written path."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(render_review(**kwargs), encoding="utf-8")
    return p


# --------------------------------------------------------------------------------------
# PARSE.
# --------------------------------------------------------------------------------------

_ROUND_RE = re.compile(r"^##\s+Round\s+(\d+)\s*$", re.IGNORECASE)
_H3_RE = re.compile(r"^###\s+(.+?)\s*$")
_H2_RE = re.compile(r"^##\s+(.+?)\s*$")
_SEPARATOR_CELL_RE = re.compile(r"^:?-{3,}:?$")
_FENCE_RE = re.compile(r"^\s*(```|~~~)")


def _strip_outer_pipes(line: str) -> str:
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|") and not s.endswith("\\|"):
        s = s[:-1]
    return s


def _split_row_escaped(s: str) -> List[str]:
    """Split a stripped markdown table row honoring ``\\|`` escapes only (GFM block rule)."""
    if "\\|" not in s:
        return [c.strip() for c in s.split("|")]
    cells: List[str] = []
    buf: List[str] = []
    i = 0
    n = len(s)
    while i < n:
        ch = s[i]
        if ch == "\\" and i + 1 < n and s[i + 1] == "|":
            buf.append("|")
            i += 2
            continue
        if ch == "|":
            cells.append("".join(buf).strip())
            buf = []
            i += 1
            continue
        buf.append(ch)
        i += 1
    cells.append("".join(buf).strip())
    return cells


def _find_closing_backticks(s: str, start: int, run_len: int) -> int:
    """Return the index of the next unescaped run of exactly ``run_len`` backticks, or ``-1``."""
    n = len(s)
    j = start
    while j < n:
        if s[j] == "\\" and j + 1 < n and s[j + 1] == "`":
            j += 2
            continue
        if s[j] == "`":
            k = j
            while k < n and s[k] == "`":
                k += 1
            if k - j == run_len:
                return j
            j = k
            continue
        j += 1
    return -1


def _split_row_backtick_aware(s: str) -> List[str]:
    """Split a stripped markdown table row honoring both ``\\|`` escapes and backtick code spans."""
    if "\\|" not in s and "`" not in s:
        return [c.strip() for c in s.split("|")]
    cells: List[str] = []
    buf: List[str] = []
    n = len(s)
    i = 0
    while i < n:
        ch = s[i]
        if ch == "\\" and i + 1 < n and s[i + 1] == "|":
            buf.append("|")
            i += 2
            continue
        if ch == "\\" and i + 1 < n and s[i + 1] == "`":
            buf.append("\\`")
            i += 2
            continue
        if ch == "`":
            run_end = i
            while run_end < n and s[run_end] == "`":
                run_end += 1
            run_len = run_end - i
            close_idx = _find_closing_backticks(s, run_end, run_len)
            if close_idx != -1:
                span_end = close_idx + run_len
                buf.append(s[i:span_end].replace("\\|", "|"))
                i = span_end
                continue
            buf.append(s[i:run_end])
            i = run_end
            continue
        if ch == "|":
            cells.append("".join(buf).strip())
            buf = []
            i += 1
            continue
        buf.append(ch)
        i += 1
    cells.append("".join(buf).strip())
    return cells


def _split_row(line: str, *, expected_columns: Optional[int] = None) -> List[str]:
    """Split a markdown table row into cells, honoring ``\\|`` escapes and backtick code spans.

    When ``expected_columns`` is provided (Findings = 9, Decisions = 6), standard GFM table
    splitting (honoring ``\\|`` escapes) is tried first so a stray or unbalanced backtick in one
    cell can never pair with a backtick in a later cell and swallow column boundaries. Only when
    GFM splitting yields MORE than ``expected_columns`` cells and the row contains backticks does
    the parser re-split keeping pipes inside balanced backtick code spans (such as
    `` `re.I | re.ASCII` `` or `` `\\A[a-z0-9](?:[a-z0-9]|-(?=[a-z0-9])){1,31}\\Z` ``), adopting
    that result only if it yields ``expected_columns`` cells. Without ``expected_columns``,
    backtick-aware splitting is used directly.
    """
    s = _strip_outer_pipes(line)
    if expected_columns is None:
        return _split_row_backtick_aware(s)
    escaped = _split_row_escaped(s)
    if (
        len(escaped) == expected_columns
        or len(escaped) < expected_columns
        or "`" not in s
    ):
        return escaped
    backtick_aware = _split_row_backtick_aware(s)
    if len(backtick_aware) == expected_columns:
        return backtick_aware
    return escaped


def _is_separator(cells: Sequence[str]) -> bool:
    return bool(cells) and all(_SEPARATOR_CELL_RE.match(c or "") for c in cells)


def _is_header(cells: Sequence[str], columns: Sequence[str]) -> bool:
    if not cells:
        return False
    return cells[0].strip().lower() == columns[0].strip().lower()


def _is_empty_decisions_placeholder(cells: Sequence[str]) -> bool:
    """Return True only for an empty `(none)` placeholder row in a `### Decisions` table.

    Matches when `cells` has exactly `len(DECISION_COLUMNS)` cells, the first cell is `(none)`
    case-insensitively after stripping whitespace, and every remaining cell in `cells[1:]` is empty
    after stripping whitespace. A `(none)` row carrying non-whitespace text in any remaining cell
    returns False so real decisions recorded under an irregular ID are not dropped silently.
    """
    return (
        len(cells) == len(DECISION_COLUMNS)
        and cells[0].strip().lower() == "(none)"
        and all(not cell.strip() for cell in cells[1:])
    )


def parse_review_text(text: str, path: Optional[Path] = None) -> ReviewDocument:
    """Parse a `.review.md` body into a :class:`ReviewDocument`.

    Front-matter fields are read through ``artifact_meta.read_text`` (spec 45xew-rij49 C5a); the review
    body grammar of rounds, findings, and decisions stays here (N3).

    NEVER raises on malformed content. A row with the wrong cell count, an unrecognized severity, or
    an unrecognized decision produces a :class:`Diagnostic` while every well-formed row around it is
    still returned, so one bad row cannot blind a gate to the rest of the table.
    """
    from agent_workflows import artifact_meta as _am

    diagnostics: List[Diagnostic] = []
    meta: Dict[str, str] = {}
    first_lines = (text or "").lstrip("\ufeff").splitlines()
    starts_with_yaml = bool(first_lines and first_lines[0].strip() == "---")
    mirror_data: Optional[Dict[str, Any]] = None
    try:
        mirror_data = _am.parse_review_mirror(text)
    except ValueError:
        mirror_data = None

    if mirror_data is not None:
        subj = str(mirror_data.get("subject") or "").strip()
        stype = str(mirror_data.get("subject_type") or "").strip()
        if subj:
            meta["subject-id"] = subj
        if stype:
            meta["subject-type"] = stype
    elif not starts_with_yaml:
        st = _am.read_text(text)
        fields = st.fields or {}
        for field in (
            "subject-id",
            "subject-type",
            "reviewed-at",
            "reviewer",
            "verdict",
        ):
            raw_val = fields.get(field.replace("-", "_"))
            if raw_val is None:
                continue
            val = raw_val.strip() if isinstance(raw_val, str) else str(raw_val).strip()
            if val:
                meta[field] = val
    rounds: List[Round] = []

    cur_num: Optional[int] = None
    cur_line = 0
    cur_section = ""
    cur_findings: List[Finding] = []
    cur_decisions: List[Decision] = []
    seen_numbers: Dict[int, int] = {}
    in_fence = False

    def _flush() -> None:
        if cur_num is None:
            return
        rounds.append(
            Round(
                number=cur_num,
                findings=tuple(cur_findings),
                decisions=tuple(cur_decisions),
                line=cur_line,
            )
        )

    lines = text.splitlines()
    for idx, raw in enumerate(lines, start=1):
        if ("`" in raw or "~" in raw) and _FENCE_RE.match(raw):
            in_fence = not in_fence
            continue
        if in_fence:
            continue

        if raw.startswith("##"):
            mr = _ROUND_RE.match(raw)
            if mr:
                _flush()
                cur_findings = []
                cur_decisions = []
                cur_section = ""
                cur_num = int(mr.group(1))
                cur_line = idx
                if cur_num in seen_numbers:
                    diagnostics.append(
                        Diagnostic(
                            idx,
                            D_DUPLICATE_ROUND,
                            f"round {cur_num} appears more than once "
                            f"(first at line {seen_numbers[cur_num]}); "
                            "round numbers must be unique and ascending",
                        )
                    )
                seen_numbers[cur_num] = idx
                continue

            mh3 = _H3_RE.match(raw)
            if mh3:
                cur_section = mh3.group(1).strip().lower()
                continue

            mh2 = _H2_RE.match(raw)
            if mh2:
                # Some other `##` section (not a Round): leaves any round context alone but ends the
                # current table context so a stray table below is not attributed to Findings.
                cur_section = ""
                continue

        if cur_num is None:
            continue

        if not raw.strip().startswith("|"):
            continue

        expected_cols: Optional[int] = None
        if cur_section.startswith(H_FINDINGS.lower()):
            expected_cols = len(FINDING_COLUMNS)
        elif cur_section.startswith(H_DECISIONS.lower()):
            expected_cols = len(DECISION_COLUMNS)
        else:
            continue

        cells = _split_row(raw, expected_columns=expected_cols)
        if _is_separator(cells):
            continue

        if cur_section.startswith(H_FINDINGS.lower()):
            if _is_header(cells, FINDING_COLUMNS):
                continue
            if len(cells) != len(FINDING_COLUMNS):
                diagnostics.append(
                    Diagnostic(
                        idx,
                        D_MALFORMED_ROW,
                        f"findings row has {len(cells)} cells, expected "
                        f"{len(FINDING_COLUMNS)} ({', '.join(FINDING_COLUMNS)})",
                    )
                )
                continue
            sev = cells[1].strip().lower()
            dec = cells[7].strip().lower()
            fid = cells[0].strip()
            if sev not in _SEVERITY_RANK:
                diagnostics.append(
                    Diagnostic(
                        idx,
                        D_UNKNOWN_SEVERITY,
                        f"{fid or 'row'}: severity {cells[1].strip()!r} is not one of "
                        f"{'|'.join(SEVERITIES)}",
                    )
                )
            if dec not in DECISIONS:
                diagnostics.append(
                    Diagnostic(
                        idx,
                        D_UNKNOWN_DECISION,
                        f"{fid or 'row'}: decision {cells[7].strip()!r} is not one of "
                        f"{'|'.join(DECISIONS)}",
                    )
                )
            cur_findings.append(
                Finding(
                    id=fid,
                    severity=sev,
                    scope=cells[2],
                    area=cells[3],
                    evidence=cells[4],
                    finding=cells[5],
                    remediation_risk=cells[6],
                    decision=dec,
                    resolution=cells[8],
                    line=idx,
                )
            )
            continue

        if cur_section.startswith(H_DECISIONS.lower()):
            if _is_header(cells, DECISION_COLUMNS):
                continue
            if len(cells) != len(DECISION_COLUMNS):
                diagnostics.append(
                    Diagnostic(
                        idx,
                        D_MALFORMED_ROW,
                        f"decisions row has {len(cells)} cells, expected "
                        f"{len(DECISION_COLUMNS)} ({', '.join(DECISION_COLUMNS)})",
                    )
                )
                continue
            if _is_empty_decisions_placeholder(cells):
                continue
            cur_decisions.append(
                Decision(
                    id=cells[0],
                    question=cells[1],
                    chosen=cells[2],
                    alternatives=cells[3],
                    basis=cells[4],
                    reversible=cells[5],
                    line=idx,
                )
            )
            continue

    _flush()

    required_meta_fields = (
        ("subject-id", "subject-type")
        if mirror_data is not None
        else ("subject-id", "subject-type", "reviewed-at", "reviewer", "verdict")
    )
    for field in required_meta_fields:
        if not meta.get(field):
            diagnostics.append(
                Diagnostic(0, D_MISSING_META, f"missing required `- {field}:` metadata")
            )

    # FAIL CLOSED on the subject TYPE, deliberately: an absent or unknown type is a diagnostic, NEVER
    # a default of `ipd`. Defaulting would make resolution silently pick the plans tree, so a record
    # that lost its type in a migration would still pass while a genuine spec subject read as
    # dangling - the whole failure mode this field exists to prevent.
    subject_type = (meta.get("subject-type") or "").strip().lower()
    if subject_type and subject_type not in SUBJECT_TYPES:
        diagnostics.append(
            Diagnostic(
                0,
                D_UNKNOWN_SUBJECT_TYPE,
                f"subject type {subject_type!r} is not one of {'|'.join(SUBJECT_TYPES)}",
            )
        )
    if not rounds:
        diagnostics.append(
            Diagnostic(0, D_NO_ROUNDS, "no `## Round <N>` section found")
        )

    return ReviewDocument(
        subject_id=meta.get("subject-id", ""),
        subject_type=subject_type,
        reviewed_at=meta.get("reviewed-at", ""),
        reviewer=meta.get("reviewer", ""),
        verdict=meta.get("verdict", ""),
        rounds=tuple(rounds),
        diagnostics=tuple(diagnostics),
        path=path,
    )


@functools.lru_cache(maxsize=1024)
def _parse_review_file_cached(
    path_str: str, mtime_ns: int, size: int
) -> ReviewDocument:
    p = Path(path_str)
    text = p.read_text(encoding="utf-8")
    return parse_review_text(text, path=p)


def parse_review_file(path) -> ReviewDocument:
    """Read and parse a `.review.md`. An unreadable file yields a diagnostic, never an exception."""
    p = Path(path)
    try:
        st = p.stat()
        return _parse_review_file_cached(str(p.resolve()), st.st_mtime_ns, st.st_size)
    except OSError as exc:
        return ReviewDocument(
            subject_id="",
            subject_type="",
            reviewed_at="",
            reviewer="",
            verdict="",
            rounds=(),
            diagnostics=(Diagnostic(0, D_UNREADABLE, f"cannot read: {exc}"),),
            path=p,
        )


def iter_review_files(repo_root):
    """Yield every `*.review.md` under the repo's reviews tree(s), sorted, de-duplicated.

    Discovery goes through :func:`review_dirs` (the record-path authority plus the documented
    bare-repo fallback), which is why E-06's check needs no path literal of its own.
    """
    seen = set()
    for base in review_dirs(repo_root):
        for p in sorted(base.rglob("*.review.md")):
            if p.name == "README.md":
                continue
            try:
                key = str(p.resolve())
            except OSError:
                continue
            if key in seen:
                continue
            seen.add(key)
            yield p


# --------------------------------------------------------------------------------------
# The shared gating comparison. Defined ONCE here so Order 02 and Order 03 cannot diverge.
# --------------------------------------------------------------------------------------


def is_gating(severity: str, threshold: str) -> bool:
    """True iff a finding of ``severity`` is at or above ``threshold`` and therefore gates.

    ``threshold`` of ``off`` disables gating entirely and always returns False. An unrecognized
    severity or threshold returns False (fail-open on GARBAGE only, never on a valid lower-severity
    finding), because a typo must not silently manufacture a block; the parser separately reports the
    unknown value as a diagnostic, so the bad data is still visible.
    """
    sev = (severity or "").strip().lower()
    thr = (threshold or "").strip().lower()
    if thr in ("off", ""):
        return False
    if sev not in _SEVERITY_RANK or thr not in _SEVERITY_RANK:
        return False
    return _SEVERITY_RANK[sev] >= _SEVERITY_RANK[thr]


# --------------------------------------------------------------------------------------
# The shared "does this artifact's review block its dependents?" predicate (Order 03 / 98det-qay16).
#
# WHY IT LIVES HERE AND NOT IN A RUNNER. Order 03 must apply one identical rule on FOUR
# authority surfaces: `oc_runipd.dependency_status`, `agy_runipd.dependency_status`,
# `check_engine.evaluate_ipd_dependencies`, and `ipd_set_plan`'s Set compiler. Verified at
# execution time: NEITHER runner imports the other and neither imports any shared runner
# library, which is the exact duplication the in-flight `rununify` Set (orchestrator
# `25fuk-xir76`) exists to fix. Importing one runner from the other would create the first such
# coupling and collide with that extraction, so the predicate lands in THIS module, which
# already owns findings parsing and is already imported by `check_engine`.
#
# SCOPE LIMIT, stated plainly because it is easy to overread: this blocks on a RECORDED
# unresolved gating finding. A reviewer who records nothing is outside deterministic reach
# (the deliberate `absent -> silent` design of Order 02's E-07(a)), so the honest claim is
# "recorded unresolved gating findings now block dependents", NOT "unsound work cannot
# release dependents".
# --------------------------------------------------------------------------------------


class GatingBlock(NamedTuple):
    """Why an artifact's review blocks its dependents: enough to name the ROOT CAUSE to an operator.

    ``kind`` is ``"finding"`` (a real unresolved gating row) or ``"malformed"`` (a review artifact
    that exists but cannot be parsed, so its findings cannot be checked). ``finding_id`` and
    ``severity`` are the empty string for the malformed case, where no row could be read.

    ``plan_id6`` KEEPS ITS PLAN-FLAVOURED NAME DELIBERATELY, decided in revsweep ``22mut-gek28`` when that
    plan renamed :func:`subject_gating_blocks`. It holds the SUBJECT's id6 whatever the subject's type,
    so the word is imprecise; it is left alone because renaming a public attribute of a returned record
    is a wider change than the predicate rename the maintainer ruled in, reaching every construction
    site and any consumer reading the attribute. Read it as "the reviewed artifact's id6".
    """

    plan_id6: str
    finding_id: str
    severity: str
    decision: str
    kind: str
    review_path: str
    detail: str

    def describe(self) -> str:
        """One operator-facing clause naming the blocking cause (never a bare 'not satisfied')."""
        if self.kind == "malformed":
            return "{0}: review artifact is malformed ({1})".format(
                self.plan_id6, self.detail
            )
        return "{0}: review finding {1} is {2}/{3} and unresolved".format(
            self.plan_id6, self.finding_id, self.severity, self.decision
        )


def _meta_records_root_for_review(
    repo_root: Path, subject_id6: str, records_root: Optional[Path]
) -> Optional[Path]:
    """Return the companion-staged records root when it holds ``subject_id6``'s log, else ``records_root``."""
    try:
        from agent_workflows import lane_containment as _lc

        staged_root = _lc.companion_staged_records_root(Path(repo_root))
        if (
            staged_root is not None
            and (staged_root / "meta" / f"{subject_id6}.jsonl").is_file()
        ):
            return staged_root
    except Exception:
        pass
    return records_root


def _cached_subject_review_files(
    repo_root: Path, wanted: str
) -> Tuple[List[Path], Dict[Path, str]]:
    """Return ``(paths, kinds_by_path)`` for ``wanted`` from cached ``review_files`` rows.

    Consults ``artifact_meta.review_rows`` (backed by the SQLite ``review_files`` table) for
    every review under the repository's records root, and falls back to scanning only any
    external legacy review directory outside ``records_root`` (for example ``.agents/reviews``).
    Honors ``selectors.current_scan_cache()`` when active so repeated lookups in a single
    ``scan_once()`` scope coalesce while ``selectors.drop_scan()`` invalidates them.
    """
    from agent_workflows import artifact_core as _core
    from agent_workflows import artifact_meta as _am
    from agent_workflows import selectors as _selectors

    root = Path(repo_root)
    scan_cache = _selectors.current_scan_cache()
    cache_key = None
    if scan_cache is not None:
        try:
            cache_key = (
                "review_findings.cached_subject_files",
                str(root.resolve()),
                wanted,
            )
            if cache_key in scan_cache:
                cached_paths, cached_kinds = scan_cache[cache_key]
                return list(cached_paths), dict(cached_kinds)
        except OSError:
            cache_key = None

    out: List[Path] = []
    kinds: Dict[Path, str] = {}
    seen: set[str] = set()

    def _add(p: Path, kind: Optional[str] = None) -> None:
        try:
            key = str(p.resolve())
        except OSError:
            return
        if key in seen:
            if kind and p not in kinds:
                kinds[p] = kind
            return
        seen.add(key)
        out.append(p)
        if kind:
            kinds[p] = kind

    rec_resolved: Optional[Path] = None
    ctx = None
    records_root: Optional[Path] = None
    scan_repo: Optional[Path] = None
    try:
        ctx = _am.legacy_context(root)
        records_root = Path(ctx.logical_roots["records"])
        scan_repo = _am._scan_repo_root(ctx, records_root)
        if records_root.is_dir():
            rec_resolved = records_root.resolve()
    except Exception:
        rec_resolved = None

    if (
        rec_resolved is not None
        and ctx is not None
        and _core.is_valid_artifact_id(wanted)
    ):
        try:
            rows = _am.review_rows(wanted, project_context=ctx)
        except Exception:
            rows = []
        for row in rows:
            try:
                abs_p = _am.source_path(row["path"], records_root, scan_repo)
            except Exception:
                continue
            if not abs_p.is_file():
                continue
            row_kind = row["review_kind"] if row.get("parse_ok") else "unparsed"
            _add(abs_p, row_kind)

    if not _core.is_valid_artifact_id(wanted):
        for p in iter_review_files(root):
            if (parse_review_file(p).subject_id or "").strip() != wanted:
                continue
            _add(p)
    else:
        meta_root = _meta_records_root_for_review(root, wanted, records_root)
        for base in review_dirs(root):
            try:
                base_res = base.resolve()
            except OSError:
                continue
            if rec_resolved is not None and (
                base_res == rec_resolved or base_res.is_relative_to(rec_resolved)
            ):
                continue
            for p in sorted(base.rglob("*.review.md")):
                if p.name == "README.md":
                    continue
                if (parse_review_file(p).subject_id or "").strip() != wanted:
                    continue
                _add(
                    p,
                    _am.review_kind_for_file(
                        p, subject_id6=wanted, records_root=meta_root
                    ),
                )

    out.sort(key=str)
    if scan_cache is not None and cache_key is not None:
        scan_cache[cache_key] = (tuple(out), dict(kinds))
    return out, kinds


def subject_gating_blocks(
    repo_root, subject_id6: str, threshold: Optional[str] = None
) -> Tuple[GatingBlock, ...]:
    """Every recorded reason ``subject_id6``'s review blocks its dependents, in deterministic order.

    THE PREDICATE IS ARTIFACT-NEUTRAL AND SO IS ITS NAME, since revsweep ``22mut-gek28`` (`revsweep-05`)
    renamed it from ``plan_gating_blocks``. Since revsweep ``63dan-juy45`` the record names its subject
    with ``- Subject-Id:``/``- Subject-Type:``, so this function answers the question for ANY
    reviewable artifact: it matches the id6 against whatever the record declares as its subject and
    never consults the type. ``subject`` is deliberately the SAME word the record's own field uses, so
    one concept keeps one name across the field, the parameter, and the predicate. The parameter stays
    POSITIONAL-compatible because four of the five call sites pass positionally.

    An EMPTY tuple means "nothing recorded blocks dependents", which is the answer for an artifact with
    no review artifact at all. The three failure modes deliberately MIRROR Order 02's
    ``check_engine.evaluate_review_finding_escalation`` so the cascade and the escalation gate cannot
    disagree about what counts as blocking:

    (a) NO review artifact -> EMPTY (silent). Required for safety, not laziness: zero ``.review.md``
        files exist against 428 plans, so a fail-closed absent case would block the entire corpus.
    (b) Artifact PRESENT but malformed -> BLOCKING. A file that exists but cannot be trusted is an
        error, not an absence; treating it as an absence is the evasion path (a ``HGIH`` typo would
        otherwise slip past :func:`is_gating` silently).
    (c) Threshold ``off`` -> EMPTY, the gate is disabled entirely.

    Current-round semantics come from :meth:`ReviewDocument.current_findings`, so a finding raised in
    round 1 and fixed in round 2 never blocks. Only decisions OTHER than ``fixed`` block, matching
    :attr:`Finding.is_resolved`.

    Never raises: an unreadable tree or a missing config yields an empty tuple, because a crashing
    gate is a disabled gate.
    """
    root = Path(repo_root)
    if threshold is None:
        try:
            from agent_workflows import config as _cfg

            threshold = _cfg.findings_gate_threshold(root)
        except Exception:
            return ()
    thr = str(threshold).strip().lower()
    if thr in ("off", ""):
        return ()  # (c) disabled outright: do no work at all.

    wanted = (subject_id6 or "").strip()
    if not wanted:
        return ()

    from agent_workflows import selectors as _selectors

    scan_cache = _selectors.current_scan_cache()
    result_key = None
    if scan_cache is not None:
        try:
            result_key = (
                "review_findings.gating_blocks",
                str(root.resolve()),
                wanted,
                thr,
            )
            if result_key in scan_cache:
                return scan_cache[result_key]
        except OSError:
            result_key = None

    out: List[GatingBlock] = []
    try:
        review_paths, _ = _cached_subject_review_files(root, wanted)
    except Exception:
        return ()
    for path in review_paths:
        doc = parse_review_file(path)
        # Matches the record's ARTIFACT-NEUTRAL subject id. The id6 alone identifies the artifact
        # (ids are unique across trees), so this predicate needs no `Subject-Type` filter and keeps
        # working unchanged for a spec-subject record.
        if (doc.subject_id or "").strip() != wanted:
            continue
        if doc.diagnostics:
            # (b) present but unparseable -> block, and say which codes so the operator can repair it.
            codes = ", ".join(sorted({d.code for d in doc.diagnostics}))
            out.append(
                GatingBlock(
                    plan_id6=wanted,
                    finding_id="",
                    severity="",
                    decision="",
                    kind="malformed",
                    review_path=str(path),
                    detail=codes,
                )
            )
            continue
        for finding in doc.current_findings():
            if finding.is_resolved:
                continue
            if not is_gating(finding.severity, thr):
                continue
            out.append(
                GatingBlock(
                    plan_id6=wanted,
                    finding_id=finding.id,
                    severity=finding.severity,
                    decision=finding.decision,
                    kind="finding",
                    review_path=str(path),
                    detail="",
                )
            )
    result = tuple(out)
    if scan_cache is not None and result_key is not None:
        scan_cache[result_key] = result
    return result


# NO BOOLEAN CONVENIENCE WRAPPER LIVES HERE, deliberately. `plan_blocks_dependents` used to, a one
# line `return bool(subject_gating_blocks(...))`; revsweep `22mut-gek28` DELETED it on the maintainer's
# 2026-09-04 ruling after re-verifying it had ZERO callers, no direct test, and no `__all__` entry.
# A caller that needs only a verdict should write `bool(subject_gating_blocks(...))` at the call site,
# because a caller that must TELL THE OPERATOR WHY needs the tuple anyway, and a block whose message
# does not name its cause is the failure mode this Set exists to remove.


# --------------------------------------------------------------------------------------
# The shared "did a review actually happen?" ATTESTATION predicate (revsweep `27xuw-yag50` E-04).
#
# WHY IT LIVES HERE. It answers a question about REVIEW RECORDS, and this module is the single
# writer, parser, and discoverer of those records. Both callers that must enforce it - the FORKED
# `specs.run_set` and `status_set.validate_transition_allowed`, reached by two different CLI
# spellings of the same operation - already import from here for the GATING predicate, so putting
# the attestation beside it means one import and, critically, ONE COPY. Installing this in only one
# of the two setters would be bypassed by choosing the other spelling, which is the exact defect
# `apprvguard` 90cig-mux28 documented in `status_set.validate_transition_allowed`.
#
# WHAT IT IS AND IS NOT, stated plainly because overselling it is the failure mode. It is the
# `evidence` KIND of authority that `attention_contract.APPROVAL_FLOOR` already describes: presence,
# format, and resolvability of a citation are enforced; SEMANTIC verification that a competent review
# happened is NOT and cannot be. Spec `76hik-sih74` Section 6.1 states the same limit for plans. So the
# honest claim is "a review occurred and was recorded", never "the spec was reviewed well".
#
# WHY A RECORD AND NOT A HISTORY RECEIPT (spec `52put-kuc22` R-11, plan OQ-02). A history line is written
# by the same agent making the transition, in the same file, in the same breath, so it attests only
# that the agent CLAIMED a review. The repository already learned this distinction on the plan side:
# `steps/s7-finalize.md`, "Write the structured Readiness field" says the history prose "IS NOT THE MACHINE SIGNAL" and a consumer finding
# no structured field FAILS CLOSED. A separate record with a verdict and findings is at least an
# artifact whose absence is DETECTABLE.
#
# GRANDFATHERING IS STRUCTURAL, NOT A DATE (`27xuw-yag50` DECISION D2). `TRANSITION_AUTHORITY` is consulted
# only when a transition is ATTEMPTED (`specs.py` and `status_set.py` both look up `->{new}` at set
# time), so the 20 specs already at `approved`/`implemented` are never re-tested: they are not
# transitioning. No cutover constant is needed, and adding one would be dead configuration implying a
# check that does not exist. The one real consequence, deliberately kept: a spec moved BACKWARD to
# `to-review` for re-review must produce a record to return to `reviewed`. That is the gate working.
# --------------------------------------------------------------------------------------


def subject_review_records(repo_root, subject_id6: str) -> Tuple[Path, ...]:
    """Every review record naming ``subject_id6`` as its subject, in deterministic order.

    Includes a record that fails to PARSE; judging conformance is :func:`review_attestation_missing`'s
    job, and a caller listing "what exists" must see a malformed file rather than have it vanish.

    Looks up candidate review files through cached ``review_files`` rows in ``artifact_meta``.
    Never raises: an unreadable tree yields an empty tuple.
    """
    wanted = (subject_id6 or "").strip()
    if not wanted:
        return ()
    out: List[Path] = []
    try:
        paths, _ = _cached_subject_review_files(Path(repo_root), wanted)
    except Exception:
        return ()
    for path in paths:
        doc = parse_review_file(path)
        if (doc.subject_id or "").strip() == wanted:
            out.append(path)
    return tuple(out)


def _cached_gate_review_in_reviews_table(
    repo_root: Path, subject_id6: str, subject_type: str
) -> bool:
    """True when cached ``reviews`` rows attest a gate review for ``subject_id6`` of ``subject_type``.

    Uses ``artifact_meta.query(latest_gate_review_of=...)`` so log-only subjects whose review
    events live in ``reviews`` without a legacy ``.review.md`` file are recognized.
    """
    from agent_workflows import artifact_core as _core
    from agent_workflows import artifact_meta as _am

    if not _core.is_valid_artifact_id(subject_id6):
        return False
    try:
        ctx = _am.legacy_context(Path(repo_root))
        records_root = Path(ctx.logical_roots["records"])
        if not records_root.is_dir():
            return False
        with _am.ephemeral_if_uninitialized():
            rows = _am.query(latest_gate_review_of=subject_id6, project_context=ctx)
    except Exception:
        return False
    want_type = (subject_type or "").strip().lower()
    return any(
        (getattr(st, "type", "") or "").strip().lower() == want_type for st in rows
    )


def review_attestation_missing(
    repo_root, subject_id6: str, subject_type: str = "spec"
) -> Optional[str]:
    """Why ``subject_id6`` has NO conforming review record, or ``None`` when one exists.

    THE ONE ATTESTATION PREDICATE. The setter and the checker both consult THIS function; neither
    reimplements the rule, so the refusal a user meets and the finding a check reports cannot
    disagree about the same spec.

    A record is CONFORMING when it (a) names this subject via ``- Subject-Id:``, (b) declares
    ``- Subject-Type:`` matching ``subject_type``, and (c) PARSES with no diagnostics. All three are
    required, and (c) is the one worth arguing about: a record that exists but cannot be parsed proves
    nothing about what it says, and the identical judgement is already made by
    :func:`subject_gating_blocks` case (b), which treats a malformed record as BLOCKING rather than
    absent. Accepting an unparseable record here while that function blocks on it would let one file
    be simultaneously good enough to attest a review and bad enough to block an approval.

    FAILS CLOSED. Returns a REASON STRING (never a bare bool) so the caller can name the cause and
    the recovery, which is the house rule for every refusal in this repository. An empty
    ``subject_id6`` is itself a refusal reason: an artifact with no ``- Id:`` cannot be attested,
    and silently permitting it would make the id6-less case the bypass.

    ``subject_type`` is a parameter rather than hardcoded ``"spec"`` because the record vocabulary is
    artifact-neutral (:data:`SUBJECT_TYPES`) and a future type must not need this function reopened.
    It is NOT a licence to widen enforcement: the only CALLER today is the spec `->reviewed`
    transition. Plans deliberately stay silent on a missing review (see :func:`subject_gating_blocks`
    case (a): zero review files existed against 428 plans), and this function does not change that,
    because nothing consults it for a plan.
    """
    wanted = (subject_id6 or "").strip()
    want_type = (subject_type or "").strip().lower()
    if not wanted:
        return "the artifact carries no `- Id:` bullet, so no review record can be matched to it"

    malformed: List[str] = []
    wrong_type: List[str] = []
    conforming: List[Path] = []
    try:
        candidates, cached_kinds = _cached_subject_review_files(Path(repo_root), wanted)
    except Exception:
        candidates, cached_kinds = [], {}

    for path in candidates:
        doc = parse_review_file(path)
        if (doc.subject_id or "").strip() != wanted:
            continue
        if doc.diagnostics:
            codes = ", ".join(sorted({d.code for d in doc.diagnostics}))
            malformed.append("{0} ({1})".format(path, codes))
            continue
        if (doc.subject_type or "").strip().lower() != want_type:
            wrong_type.append(
                "{0} (Subject-Type: {1})".format(path, doc.subject_type or "absent")
            )
            continue
        conforming.append(path)

    if conforming:
        # Spec 45xew-rij49 4.4 SR-601 (plan 24nef-poc55 E-12): a conforming record attests the review ONLY
        # when it is a GATE review. A refinement record (the `specflow` spec-refinement rounds)
        # improves a spec but never clears it for `reviewed`. The kind comes from the
        # `artifact_meta` cache, built for THIS `repo_root` so a lane worktree's uncommitted review
        # files are judged as they are on disk.
        kinds = _attestation_review_kinds(
            repo_root, wanted, conforming, cached_kinds=cached_kinds
        )
        if any(k == "gate" for k in kinds.values()):
            return None
        return (
            "every review record naming {0} is a REFINEMENT review, which never attests the "
            "`reviewed` transition; a GATE review (`/aw-spec-review`) is required: {1}".format(
                wanted, "; ".join(str(p) for p in conforming)
            )
        )

    if malformed:
        return "a review record naming {0} exists but does NOT parse, so it attests nothing: {1}".format(
            wanted, "; ".join(malformed)
        )
    if wrong_type:
        return (
            "a review record naming {0} exists but declares a different subject type "
            "(expected {1}): {2}".format(wanted, want_type, "; ".join(wrong_type))
        )
    if not candidates and _cached_gate_review_in_reviews_table(
        Path(repo_root), wanted, want_type
    ):
        return None
    return "no review record names {0} as its `- Subject-Id:`".format(wanted)


def _attestation_review_kinds(
    repo_root,
    subject_id6: str,
    paths: Sequence[Path],
    *,
    cached_kinds: Optional[Dict[Path, str]] = None,
) -> Dict[Path, str]:
    """Resolve ``review_kind`` for each conforming review file, metadata-first.

    Reads cached ``artifact_meta.review_rows`` entries (which prefer logged ``op: "review"``
    events and mark unparsed files ``"unparsed"``) for files under ``records_root``, and calls
    ``artifact_meta.review_kind_for_file`` (checking companion-staged or ``records_root`` metadata
    logs before explicit path markers) for uncached files outside ``records_root``.
    """
    from agent_workflows import artifact_meta as _am

    if cached_kinds is not None and all(p in cached_kinds for p in paths):
        return {p: cached_kinds[p] for p in paths}

    ctx = _am.legacy_context(Path(repo_root))
    records_root = Path(ctx.logical_roots["records"]).resolve()
    meta_root = _meta_records_root_for_review(
        Path(repo_root), subject_id6, records_root
    )
    try:
        rows = _am.review_rows(subject_id6, project_context=ctx)
    except Exception:
        rows = []
    cached: Dict[str, str] = {
        r["path"]: (r["review_kind"] if r["parse_ok"] else "unparsed") for r in rows
    }
    out: Dict[Path, str] = {}
    for p in paths:
        if cached_kinds is not None and p in cached_kinds:
            out[p] = cached_kinds[p]
            continue
        try:
            rel = Path(p).resolve().relative_to(records_root).as_posix()
        except ValueError:
            rel = None
        if rel is not None and rel in cached:
            out[p] = cached[rel]
        else:
            out[p] = _am.review_kind_for_file(
                p, subject_id6=subject_id6, records_root=meta_root
            )
    return out


# --------------------------------------------------------------------------------------
# The ESCALATION RETURN PATH (Set rdyrecheck, Order 01 / plan 39vic-bis53, E-07).
#
# THE DEFECT, WHICH IS THE SAME ONE AS THE READINESS RE-CHECK'S, ONE LAYER UP. The escalation is
# defined in ONE DIRECTION ONLY: `plan-review.md` requires an unfixed finding at or above the gate
# threshold to be escalated INTO the plan as a `- Blocking: yes` open question carrying
# `- Finding: <ID>`. NOTHING defines the return path. So when the maintainer ANSWERS that question,
# the question goes `- Status: resolved` while the FINDING stays `OPEN` in the typed review record
# forever, and `subject_gating_blocks` reads that column and keeps blocking.
#
# MEASURED at HEAD `ce33d3c1` when plan 39vic-bis53 was authored: `60baj-rag88` PR-002 (HIGH), `99gid-nim11` PR-801
# (BLOCKER), `97kar-sop54` PR-002 (HIGH), `52qoz-biz65` PR-904 (HIGH) and `20bon-pen51` PR-401 (BLOCKER) were ALL
# still `OPEN` while every one of their escalated questions was `- Status: resolved` with the
# maintainer's 2026-09-10 answer recorded.
#
# WHY IT APPENDS A ROUND RATHER THAN SKIPPING THE FINDING. Making a consumer IGNORE a finding whose
# question is resolved would clear a plan on an INFERENCE about another artifact's contents rather
# than on that artifact's own record, which is fail-open and leaves no audit trail. Appending a new
# `## Round <n>` that marks the finding `fixed` and cites the answered question is the opposite: the
# review record itself now says what happened, `current_findings()` stops returning it by the
# existing current-round semantics, and the change is visible in a diff.
# --------------------------------------------------------------------------------------

#: An open question's `- Finding: <ID>` back-reference, which is the JOIN KEY for the return path.
#:
#: Matching on this field rather than on prose is the whole point: the escalation contract REQUIRES
#: the question to carry it, so the match is made on a declared identity and never on a guess about
#: which finding a question is "about". Accepts single or comma-separated finding ids.
_OQ_FINDING_REF_RE = re.compile(r"(?mi)^-[ \t]*Finding:[ \t]*(.+?)[ \t]*$")


class StaleFinding(NamedTuple):
    """A finding still recorded unresolved whose ESCALATED question has since been ANSWERED.

    ``question_id`` / ``question_status`` come from the PLAN, ``finding_id`` / ``severity`` /
    ``decision`` from the typed REVIEW RECORD, and ``review_path`` names the record to amend. Both
    sides are carried because the whole claim is a JOIN between two artifacts, and a report naming
    only one of them cannot be audited.
    """

    subject_id6: str
    finding_id: str
    severity: str
    decision: str
    question_id: str
    question_status: str
    review_path: str

    def describe(self) -> str:
        """One operator-facing clause naming both sides of the join and the evidence for it."""
        return (
            "{0}: finding {1} ({2}/{3}) is STALE - the question it was escalated as ({4}) is "
            "`{5}`, so the finding's own record has not caught up".format(
                self.subject_id6,
                self.finding_id,
                self.severity,
                self.decision,
                self.question_id,
                self.question_status,
            )
        )


def _resolved_escalated_questions(
    plan_text: str,
    *,
    repo_root: Any = None,
    subject_id6: Optional[str] = None,
    plan_path: Optional[Any] = None,
) -> Dict[str, Tuple[str, str]]:
    """Map ``finding_id`` -> ``(question_id, status)`` for every question carrying a `- Finding:` ref.

    EVERY such question is returned, resolved or not, because the caller must distinguish "resolved,
    so the finding is stale" from "still open, so it is NOT stale" and a pre-filtered map cannot
    express the negative case.

    When ``repo_root`` is supplied, reads unified ``v2`` + ``legacy`` open questions through
    ``open_questions.unified_open_questions`` (preserving exact finding-ID case). When
    ``repo_root`` is ``None``, reuses ``plan_readiness._open_question_blocks`` over ``plan_text``.
    """
    out: Dict[str, Tuple[str, str]] = {}
    if repo_root is not None:
        from agent_workflows import open_questions as _oq

        unified = _oq.unified_open_questions(
            repo_root, plan_path, plan_text or "", artifact_id=subject_id6
        )
        for oq in unified:
            qid = str(oq.get("id") or "").strip()
            if not qid:
                continue
            raw_finding = str(oq.get("Finding") or oq.get("finding") or "").strip()
            if not raw_finding:
                continue
            status = str(oq.get("Status") or oq.get("status") or "").strip().lower()
            for tok in re.split(r"[,;\s]+", raw_finding):
                if tok and re.match(r"^[A-Za-z][A-Za-z0-9_-]*$", tok):
                    out[tok] = (qid, status)
        return out

    from agent_workflows import ipd_schema as _sch
    from agent_workflows import plan_readiness as _pr

    for block in _pr._open_question_blocks(plan_text):
        heading = _sch.OQ_HEADING_RE.match(block[0].rstrip())
        if not heading:
            continue
        qid = heading.group(1)
        finding_ids: List[str] = []
        status_val: Optional[str] = None
        for line in block[1:]:
            m = _OQ_FINDING_REF_RE.match(line.strip())
            if m:
                for tok in re.split(r"[,;\s]+", m.group(1).strip()):
                    if tok and re.match(r"^[A-Za-z][A-Za-z0-9_-]*$", tok):
                        finding_ids.append(tok)
                continue
            m2 = re.match(r"(?i)^-[ \t]*Status:[ \t]?(.*)$", line.strip())
            if m2 and status_val is None:
                status_val = m2.group(1).strip().lower()
        for fid in finding_ids:
            out[fid] = (qid, status_val or "")
    return out


def stale_escalated_findings(
    repo_root,
    subject_id6: str,
    plan_text: str,
    threshold: Optional[str] = None,
    *,
    plan_path: Optional[Any] = None,
) -> Tuple[StaleFinding, ...]:
    """Every finding that still BLOCKS while the question it was escalated as is RESOLVED.

    THE MATCH IS MADE ON DECLARED IDENTITY. A finding is reported stale only when a question in the
    plan carries `- Finding: <that id>` AND that question's `- Status:` is ``resolved``. A question
    that is still open does NOT make its finding stale, which is the negative case that keeps this
    from becoming a blanket amnesty.

    IT ONLY EVER REPORTS FINDINGS THAT CURRENTLY BLOCK, by intersecting with
    :func:`subject_gating_blocks`. Two consequences worth stating: a finding below the gate threshold
    is never reported (it blocks nothing, so there is nothing to clear), and a MALFORMED review record
    is never reported either (its block has no ``finding_id``, and a record that cannot be parsed must
    be repaired by a human rather than amended by a tool).

    Pure with respect to disk: reads, never writes. Deterministic order (by finding id).
    """
    wanted = (subject_id6 or "").strip()
    if not wanted:
        return ()
    refs = _resolved_escalated_questions(
        plan_text or "",
        repo_root=repo_root,
        subject_id6=wanted,
        plan_path=plan_path,
    )
    if not refs:
        return ()
    out: List[StaleFinding] = []
    for block in subject_gating_blocks(repo_root, wanted, threshold):
        if block.kind != "finding" or not block.finding_id:
            continue  # a malformed record is a human's repair, not a tool's amendment.
        ref = refs.get(block.finding_id)
        if ref is None:
            continue
        qid, status = ref
        if status != "resolved":
            continue  # THE NEGATIVE CASE: an unanswered question leaves its finding blocking.
        out.append(
            StaleFinding(
                subject_id6=wanted,
                finding_id=block.finding_id,
                severity=block.severity,
                decision=block.decision,
                question_id=qid,
                question_status=status,
                review_path=block.review_path,
            )
        )
    return tuple(sorted(out, key=lambda s: s.finding_id))


def append_round_resolving_stale(
    review_path,
    stale: Sequence[StaleFinding],
    *,
    date: str,
    actor: str,
    apply: bool = False,
) -> Optional[str]:
    """Append a new ``## Round <n>`` marking each stale finding ``fixed``, citing its question.

    Returns the amended review text, or ``None`` when there is nothing to do. Writes only when
    ``apply`` is true, so the reporting path and the mutating path share one implementation and a dry
    run shows exactly what would land.

    A NEW ROUND, NEVER AN IN-PLACE EDIT OF AN EXISTING ROW. The review record is history: round 1 said
    the finding was open and that WAS true at the time. Rewriting it would destroy the audit trail and
    make the escalation look as though it never happened. :meth:`ReviewDocument.current_findings`
    already gives the last round authority, so appending is both honest and sufficient.

    THE CARRY-FORWARD IS COMPLETE, not just the stale rows. Every still-unresolved finding from the
    current round is carried into the new round UNCHANGED, because `current_findings()` returns ONLY
    the last round: a new round listing just the cleared rows would silently drop every other
    unresolved finding and clear the plan for the wrong reason. Findings already `fixed` are not
    carried, matching the existing semantics that a fixed row stops blocking.
    """
    path = Path(review_path)
    if not stale:
        return None
    doc = parse_review_file(path)
    if doc.diagnostics:
        return None  # never amend a record that does not parse.
    cur = doc.current_round()
    if cur is None:
        return None
    by_id = {s.finding_id: s for s in stale}

    rows: List[Finding] = []
    for finding in cur.findings:
        if finding.is_resolved:
            continue  # already closed; a new round need not restate it.
        s = by_id.get(finding.id)
        if s is None:
            rows.append(
                finding
            )  # carried forward UNCHANGED: still unresolved, still blocking.
            continue
        rows.append(
            finding._replace(
                decision="fixed",
                resolution=(
                    "STALE ESCALATION CLOSED {0} by {1}. The question this finding was escalated as "
                    "({2}) is `- Status: {3}`, so the finding it gated on has been answered and the "
                    "record is caught up. NO FINDING WAS RE-DERIVED and no plan content was "
                    "re-critiqued: the match was made on the question's declared `- Finding: {4}` "
                    "back-reference, not on a judgement about what the question was about. Previous "
                    "decision: {5}.".format(
                        date,
                        actor,
                        s.question_id,
                        s.question_status,
                        finding.id,
                        finding.decision,
                    )
                ),
            )
        )
    if not rows:
        return None

    lines = path.read_text(encoding="utf-8").rstrip("\n").split("\n")
    lines.append("")
    lines.append("## Round {0}".format(cur.number + 1))
    lines.append("")
    lines.append("### {0}".format(H_FINDINGS))
    lines.append("")
    lines.extend(
        _table(
            FINDING_COLUMNS,
            [
                (
                    f.id,
                    f.severity,
                    f.scope,
                    f.area,
                    f.evidence,
                    f.finding,
                    f.remediation_risk,
                    f.decision,
                    f.resolution,
                )
                for f in rows
            ],
        )
    )
    new_text = "\n".join(lines).rstrip("\n") + "\n"
    if apply:
        path.write_text(new_text, encoding="utf-8")
    return new_text
