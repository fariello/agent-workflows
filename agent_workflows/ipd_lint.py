"""Deterministic, read-only IPD linter (Set ipd-structure, Order 02).

Enforces the canonical schema (``agent_workflows.ipd_schema``) against an IPD document. This module
makes NO model calls, uses NO network, and performs NO writes. It is stdlib-only and Python 3.9
compatible.

Hard boundary (spec Section 10.1): a passing lint means only that the document conforms to the
modeled STRUCTURAL and STATE contract for the requested checkpoint. It does NOT establish semantic
coverage, correctness, meaningful atomicity, evidence sufficiency/authenticity, truthful
blocking-classification, or successful execution. Those remain the semantic reviewer's job.

Dispositions (spec Sections 13.2, 13.3): ``conforming`` (the only pass), ``quarantined`` and
``legacy/not evaluated`` (non-passing informational), and ``error`` (conformance errors). Process
exit is separate from disposition: exit 0 = evaluation succeeded with no conformance error (which
INCLUDES an evaluation that yields ``quarantined``/``legacy/not evaluated``); exit 1 = conformance
error(s); exit 2 = invocation/parse/internal failure. Authoritative gates require disposition
``conforming``, not merely exit 0.
"""

from __future__ import annotations

import argparse
import datetime
import functools
import os
import re
from pathlib import Path
from typing import (
    Any,
    Dict,
    FrozenSet,
    Iterable,
    List,
    Mapping,
    NamedTuple,
    Optional,
    Sequence,
    Tuple,
)

from agent_workflows import ipd_schema as S
from agent_workflows import layout
from agent_workflows import lifecycle_dirs as _LD
from agent_workflows import lifecycle_style as _LS
from agent_workflows import plans as _plans
from agent_workflows import selectors as _sel
from agent_workflows import term as _T
from agent_workflows.term import Term

# --------------------------------------------------------------------------------------
# Diagnostics
# --------------------------------------------------------------------------------------


class Diagnostic(NamedTuple):
    line: int  # 1-based; 0 when not tied to a line
    col: int  # 1-based; 0 when not tied to a column
    code: str  # stable rule code, e.g. IPD-E201
    message: str

    def render(self, path: str) -> str:
        return f"{path}:{self.line}:{self.col} {self.code} {self.message}"


# Stable rule codes (grouped by area).
C_PARSE = "IPD-P001"
C_META_MISSING = "IPD-M101"
C_META_DUP = "IPD-M102"
C_META_UNKNOWN = "IPD-M103"
C_META_FIELD = "IPD-M104"
C_META_PATH = "IPD-M105"
C_HEADING_ORDER = "IPD-H201"
C_HEADING_MISSING = "IPD-H202"
C_HEADING_DUP = "IPD-H203"
C_EXEC_PLACEMENT = "IPD-H204"
C_VALID_PLACEMENT = "IPD-H205"
C_ID_GRAMMAR = "IPD-I301"
C_ID_FAMILY = "IPD-I302"
C_BIJECTION = "IPD-I303"
C_WATERMARK = "IPD-I304"
C_DEPENDS = "IPD-I305"
C_EXEC_STATE = "IPD-S401"
C_VALID_STATE = "IPD-S402"
C_CROSS_STATE = "IPD-S403"
C_CHECKPOINT = "IPD-S404"
C_EXEC_HISTORY = "IPD-S405"
C_EXEC_ATTRIBUTION = (
    "IPD-S406"  # terminal history actor/summary attribution (Order 63mic-roq75)
)
C_READINESS_UNATTESTED = (
    "IPD-M107"  # `- Readiness:` present with no review verdict behind it (rdattest)
)
C_READINESS_REQUIRED = "IPD-M113"  # `- Readiness:` required at reviewed / ready-to-execute status (rdyreq 75zux-dap64)
# qpipe `90bof-xow27` E-04: a `Pipeline: quick` plan that no longer meets a quick-pipeline admission rule
# (spec `96kuv-bif43` Section 3.2). ADVISORY-ONLY: the plan falls back to the standard pipeline.
C_QUICK_PIPELINE_FALLBACK = "IPD-M114"
C_GATE_HAND_ROLLED_MOVE = (
    "IPD-M108"  # gate prescribes hand-rolled terminal lifecycle move (66kib-qek79)
)
# setidlen `90noc-joc23` E-05 (catalog I-17): the setid LENGTH refusal. `IPD-M109` is the NEXT FREE code in
# the metadata family, confirmed by comparing the IMPORTED values of every `C_*` constant rather than
# by grepping (three constants are multi-line assignments a single-line grep misses). Do NOT skip to
# `IPD-M110`, which the authoring plan named and which would leave a permanent hole at M109.
#
# A NEW CODE RATHER THAN REUSING THE GENERIC `IPD-M104`, chosen deliberately and recorded because both
# were defensible. Reuse is cheaper and keeps the code count down; a dedicated code is DIAGNOSABLE,
# which decides it here: `IPD-M104` is the catch-all "metadata field invalid" bucket already carrying
# `Kind`, `Status`, `Readiness`, `Id` and `Order` failures, so a reader seeing it learns only that
# something in the front matter is wrong. A setid-length refusal has a specific, mechanical remedy
# (pick a shorter Set, or regroup with `aw group`), and a rule with its own code is one a consumer can
# route on and a test can assert without matching prose.
C_SETID_LENGTH = "IPD-M109"  # setid over `max_length` (setidlen 90noc-joc23)
C_OQ = "IPD-Q501"
C_DISGUISED_OQ = "IPD-Q502"  # disguised stop-if-missing-human-input prose under No open questions without Attended: required
# oqv2scaffold `54suy-gox90` E-03: post-cutover plans must record open questions as structured
# `aw.question/v2` metadata-log entries owned by human decision-makers (refuses legacy Markdown
# `### OQ-*` blocks and non-human `executor`/`agent` owners).
C_OQ_V2_REQUIRED = "IPD-Q503"

#: Plans dated before this get no disguised-OQ finding, so the historical corpus is grandfathered.
DISGUISED_OQ_CUTOVER_DATE = "20261208"
C_SIZE = "IPD-Z601"
C_SIZE_DENSITY = "IPD-Z602"
C_SCOPE_PATHS = "IPD-M106"  # Scope-Paths declared-scope allowlist (Order 74set-jog30)
C_PRIORITY = "IPD-M110"  # Priority missing / unresolved / invalid at ready-to-execute gate (planprio 17mox-xoc89)
C_WORK_KIND = "IPD-M111"  # Work-Kind missing / unresolved / invalid at ready-to-execute gate (planprio 17mox-xoc89)
# gradcover Order 03 (24fod-sut42): coverage record complete and attested in ## Workflow history (spec 76hik-sih74 2.5e)
C_COVERAGE_RECORD = "IPD-M112"
C_NAME = "IPD-N001"  # filename does not match the plan grammar (awcheck Order 03)
# orchtyped `42fap-nob10` (spec `94van-duw76` R1a/R3/R7): an Order-0 orchestrator's checklist row is not a
# well-formed TYPED CHILD-TRACKING ROW. Sited in the `IPD-S4xx` state/SHAPE family because that is
# what it judges; `IPD-S407` was the next free number in that family, confirmed by comparing the
# IMPORTED values of every `C_*` constant rather than by grepping the source (three constants are
# multi-line assignments a single-line grep misses: `IPD-S406`, `IPD-M107`, `IPD-M108`).
C_ORCH_ROW = "IPD-S407"
# gradcover Order 03 (24fod-sut42): orchestrator review readiness (spec 76hik-sih74 Section 2.5d)
C_ORCH_NOT_READY = "IPD-S408"
# execevidence Order 01 (81poq-zav89, backlog 98vek-hot86): pre-transition action receipt and
# concrete validation evidence enforcement for post-cutover child IPDs.
C_EXEC_RECEIPT = "IPD-S409"
C_VALID_EVIDENCE = "IPD-S410"
EXEC_EVIDENCE_CUTOVER_DATE = "20261230"
# IPD-C8xx is the CITATION-ANCHOR area, opened fresh by citeanchor `99sok-xoj73` rather than extending
# IPD-I3xx (the id-family group, which concerns E-*/V-* identifiers and has nothing to do with
# citations). Codes are stable and are NEVER recycled; IPD-D701 is RETIRED and must not be revived.
C_CITATION_ANCHOR = (
    "IPD-C801"  # a code citation carrying no durable anchor (spec Section 10.2)
)
# writestd Order 03 (12ruw-yiv58): em and en dashes in authored prose (spec 26suj-qic41 R-07).
C_PROSE_DASH = "IPD-C802"


def _name_conformant(path: Path, legacy: bool) -> bool:
    """Return True if the plan filename conforms to the clustered ``.ipd.md`` grammar.

    Validates filenames directly against ``agent_workflows.artifact_naming``. When ``legacy=True``,
    a filename that fails ``is_plan_name_conformant`` but matches a recognized legacy shape
    (``parse_legacy_plan_name`` non-None) is accepted.
    """
    from agent_workflows import artifact_naming as _naming

    if _naming.is_plan_name_conformant(path.name, expected_type="ipd"):
        return True
    if legacy and _naming.parse_legacy_plan_name(path.name) is not None:
        return True
    return False


def _with_name_check(res, path: Path, legacy: bool):
    """Return (diagnostics, disposition) augmented with an IPD-N001 filename-conformity diagnostic.

    Additive: keeps all structural diagnostics. Respects the terminal-dir short-circuit - a file that
    lints as `legacy/not evaluated` (a grandfathered terminal-dir file, not being evaluated) is left
    alone. A nonconformant name on an EVALUATED plan forces the ERROR disposition (unless --legacy
    accepts the name)."""
    diags = list(res.diagnostics)
    disp = res.disposition
    if disp == S.DISPOSITION_LEGACY:
        return diags, disp  # not evaluated; do not add a name finding
    # Only name-check ACTUAL plan files (under a plans/ tree). A fixture or arbitrary path passed to
    # `aw ipd lint` is not subject to the plan filename grammar.
    parts = {p for p in path.parts}
    if "plans" not in parts:
        return diags, disp
    if not _name_conformant(path, legacy):
        diags.append(
            Diagnostic(
                0,
                0,
                C_NAME,
                "filename does not match the plan grammar (YYYYMMDD-<setid>-NN-<id6>-<slug>.ipd.md)",
            )
        )
        disp = S.DISPOSITION_ERROR
    return diags, disp


# IPD-D701 (em/en dash in authored prose) was RETIRED: the no-dash convention is a
# user-facing prose rule only (see GUIDING_PRINCIPLES P13, AGENTS.md execution contract).
# IPDs are internal/AI-facing artifacts, so the linter no longer flags dashes in them.


# --------------------------------------------------------------------------------------
# Fence-aware structural reader (spec Section 4.1)
# --------------------------------------------------------------------------------------


class H2(NamedTuple):
    title: str  # heading text without the leading "## "
    line: int  # 1-based line number


class Leaf(NamedTuple):
    kind: str  # "E" or "V" or "other"
    ident: str  # e.g. "E-01" (empty for "other")
    checked: bool
    text: str  # remainder after the id
    line: int
    section: str  # the enclosing H2 title
    fields: Dict[str, str]  # indented "- Key: value" sub-fields
    target: str  # for V rows: the "validates E-NN" target (empty otherwise)


class ParsedDoc(NamedTuple):
    title: str
    meta_fields: Dict[str, str]
    meta_errors: List[S.MetaError]
    h2: List[H2]
    exec_leaves: List[Leaf]
    valid_leaves: List[Leaf]
    exec_task_groups: int
    open_questions: List[Dict[str, str]]
    size_assessment: Optional[str]
    history_lines: List[Tuple[int, str]]
    gate_lines: List[Tuple[int, str]] = []
    log_format: bool = False


_FENCE_RE = re.compile(r"^(\s*)(`{3,}|~{3,})(.*)$")


def _fence_step(raw: str, fence_char: str, fence_len: int) -> Tuple[str, int, bool]:
    """Advance fenced code block state by one line using CommonMark fence rules.

    Returns ``(new_char, new_len, is_delimiter)``. Outside a fence (``not fence_char``),
    three or more leading backticks or tildes open a fence unless a backtick opening line
    contains another backtick in its info string. Inside a fence, a line closes the fence
    only when it starts with at least ``fence_len`` copies of ``fence_char`` and nothing
    but optional whitespace follows.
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


_H1_RE = re.compile(r"^# (.+)$")
_H2_RE = re.compile(r"^## (.+?)\s*$")
_H3_RE = re.compile(r"^### (.+?)\s*$")
_LEAF_RE = re.compile(r"^- \[([ x])\]\s+(.*)$")
_SUBFIELD_RE = re.compile(r"^\s+- ([A-Za-z][A-Za-z /-]*?):\s?(.*)$")
# obsevcont 47rap-wit47 (20qos-siv33): the named leaf sub-fields whose values MAY continue onto following
# lines beneath the field bullet.
#
# KEPT TO A NAMED SET ON PURPOSE (F-3). Blanket continuation absorb over every sub-field corrupts
# 100 `Execution state`, 47 `Depends on` and 2 `Result` values in the tracked corpus and newly emits
# 21 diagnostics on plans that lint clean today. The continuation read must be restricted to the
# free-text presence-gated fields whose natural shape is a multi-line block or transcript.
#
# TERMINATION RULE DIVERGENCE (F-10): this rule is deliberately NOT `leaf_action_blocks`' rule.
# An action block bounds a frozen-contract region that a blank line legitimately ends, whereas this
# rule bounds a pasted transcript or multi-line note that routinely contains blank lines or col-0
# fences. Reusing `leaf_action_blocks` leaves 978 of 2800 real evidence blocks still parsing to empty.
#
# INDENTATION-DEPTH TERMINATION (fixipdlintloop 95sig-pib90, backlog 19saf-tez33): outside a fenced
# region, `_SUBFIELD_RE` ends a continuation block only when the candidate line's indentation width
# (expanding tabs to 4-column stops, matching `_structural_lines`) is less than or equal to the
# parent sub-field bullet's indentation width. More-indented nested `- Key: value` bullets are
# absorbed into the continuation value instead of truncating it.
_CONTINUATION_SUBFIELDS: FrozenSet[str] = frozenset(
    ("Observed evidence", "Execution note")
    + S.ACTION_RECEIPT_FIELDS
    + S.EVIDENCE_BINDING_FIELDS
)


def _indent_width(line: str) -> int:
    """Return leading whitespace column width with tabs expanded to 4-column stops."""
    expanded = line.expandtabs(4)
    return len(expanded) - len(expanded.lstrip())


_BODY_FIELD_NAME_RE = re.compile(r"[A-Za-z][A-Za-z /-]*")


def _body_field(raw: str) -> Optional[Tuple[str, str]]:
    """Split an unindented ``- Field: value`` body row under an H2 into ``(field, value)``, or None.

    Body prose (N3): an open-question sub-field or the approval gate's ``- Size assessment:``.
    Metadata-block bullets are read through ``artifact_meta``, never here.
    """
    if not raw.startswith("- "):
        return None
    field, sep, value = raw[2:].partition(":")
    if not sep or not _BODY_FIELD_NAME_RE.fullmatch(field):
        return None
    return field.strip(), value.strip()


# orchtyped `42fap-nob10` (spec `94van-duw76` R1a): the TYPED CHILD-TRACKING ROW grammar, and the ONLY
# definition of it in the tree (R3). A conforming orchestrator checklist row is exactly:
#
#     - [ ] E-NN CONFIRM <child-id6> REACHED <status>
#
# FULLY ANCHORED AT BOTH ENDS ON PURPOSE. `^` refuses an over-indented row or one that merely
# CONTAINS the phrase mid-line, and `$` refuses trailing prose after the status, which is the shape a
# deliverable would take if the grammar let a row carry a second clause ("... REACHED executed and
# then re-run the suite"). Widening either anchor re-opens the place R1a exists to close.
# THE TICKED BOX IS TOLERATED (`[ x]`) because a mid-execution or hand-run orchestrator legitimately
# carries ticked rows, and shape conformance is not a statement about progress.
# CONTINUATION LINES ARE DELIBERATELY NOT MATCHED HERE. R1a leaves them unparsed as human-readable
# context and spec Section 3a limit 1 records that as an honest limit: the prose residue remains the
# semantic probe's business (`95mon-hep29` R-12), and an implementer who extends this pattern into the
# continuation lines has changed the contract and broken that division of labour.
class OrchestratorRowToken(NamedTuple):
    """One token of the orchestrator child-tracking row grammar.

    Carries BOTH the rendered form and the regex fragment so the two can only be changed together.
    """

    rendered: str
    fragment: str


ORCH_ROW_GRAMMAR: Tuple[OrchestratorRowToken, ...] = (
    OrchestratorRowToken("- [ ] ", r"- \[[ x]\] "),
    OrchestratorRowToken("E-NN", r"(E-[0-9]{2,})"),
    OrchestratorRowToken(" CONFIRM ", r" CONFIRM "),
    OrchestratorRowToken(
        "<child-id6>",
        r"((?:[a-z][a-z0-9]*(?:-[a-z0-9]+)*/)?" + S._core.ARTIFACT_ID_PATTERN + ")",
    ),
    OrchestratorRowToken(" REACHED ", r" REACHED "),
    OrchestratorRowToken("<status>", r"([A-Za-z][A-Za-z-]*)"),
)
_ORCH_ROW_GRAMMAR = ORCH_ROW_GRAMMAR


def orch_row_pattern(
    tokens: Sequence[OrchestratorRowToken] = ORCH_ROW_GRAMMAR,
) -> str:
    """Derive the anchored regex pattern from an orchestrator row grammar token sequence.

    THE TWO ANCHORS MUST BE APPLIED BY THE DERIVATION AND NOT CARRIED IN A TOKEN:
    both anchors are load-bearing ('Widening either anchor re-opens the place R1a exists
    to close') and an anchor living inside a token is an anchor a token edit can delete.
    """
    return "^" + "".join(t[1] for t in tokens) + "$"


_orch_row_pattern = orch_row_pattern


def orch_row_canonical(
    tokens: Sequence[OrchestratorRowToken] = ORCH_ROW_GRAMMAR,
) -> str:
    """Derive the canonical orchestrator row string from a grammar token sequence."""
    return "".join(t[0] for t in tokens)


_orch_row_canonical = orch_row_canonical

_ORCH_ROW_RE = re.compile(orch_row_pattern(), re.ASCII)


def _get_history_events(
    doc: ParsedDoc,
    history_loader: Optional[Any] = None,
) -> List[Dict[str, Any]]:
    """Return ``artifact_meta.history`` events when supplied, else wrap ``doc.history_lines``."""
    if history_loader is not None:
        loaded = history_loader()
        if loaded is not None:
            return loaded
    return [{"line": line} for _lineno, line in doc.history_lines]


def _read_state_field(
    state: Optional[Any],
    st_key: str,
    doc: ParsedDoc,
    meta_key: str,
    *,
    fence_guard: bool = False,
    allow_doc_fallback: bool = False,
) -> Optional[Any]:
    """Read a field from ``artifact_meta.State``, falling back to ``doc.meta_fields`` only when needed."""
    if state is not None:
        if fence_guard and meta_key not in doc.meta_fields:
            return None
        st_fields = getattr(state, "fields", None)
        if isinstance(st_fields, dict) and st_key in st_fields:
            val = st_fields[st_key]
            if val is not None:
                return val
            if not allow_doc_fallback:
                return None
        elif not allow_doc_fallback:
            return None
    return doc.meta_fields.get(meta_key)


def _read_state_status(
    state: Optional[Any],
    doc: ParsedDoc,
    *,
    fence_guard: bool = False,
) -> Optional[str]:
    """Read the raw status string from ``artifact_meta.State`` (or ``doc.meta_fields`` when absent)."""
    if state is not None:
        if (
            fence_guard
            and not getattr(doc, "log_format", False)
            and "Status" not in doc.meta_fields
        ):
            return None
        raw = getattr(state, "legacy_raw_status", None)
        if raw is None:
            raw = getattr(state, "status", None)
        if raw is not None:
            return str(raw)
        if "Status" in doc.meta_fields and doc.meta_fields["Status"] == "":
            return ""
        return None
    return doc.meta_fields.get("Status")


# ipdgates Order 63mic-roq75: parse the full terminal history line `- <date> <status> (<actor>): <msg>`
# so the post-transition attribution lint can reject a generic/empty actor + empty summary.
#
# THE ACTOR CAPTURE IS LAZY (`.*?`), NOT `[^)]*` AND NOT GREEDY (plan 58vog-kom81 E-03), and the choice is
# settled by measurement. `[^)]*` stopped at the FIRST `)`, so an actor CONTAINING parentheses (e.g.
# `opencode (its_direct/some-model)`, the shape 274 of 638 tracked plans carry in `- Author:` and that
# agents copy into `--actor`) never matched at all; `_newest_executed_history` then fell through to its
# bare-line branch and reported an EMPTY actor for a line where one is plainly present. Because
# IPD-S406 runs POST-transition, that fired AFTER the lifecycle commit and left finalize
# `committed-incomplete` with a resume instruction that could not succeed.
#
# GREEDY WOULD HAVE BEEN A REGRESSION, which is why lazy is not a style preference. Against
# `- 2026-09-08 executed (opencode/model): fixed foo(bar): baz` - a line that parses CORRECTLY today -
# greedy anchors on the LAST `):` and captures actor `opencode/model): fixed foo(bar`, silently
# corrupting it. Lazy yields actor `opencode/model` and the full message, identical to the old
# pattern's output. Measured over all 3073 tracked history records: lazy changes the captures of ZERO
# previously-parsing lines. Do NOT loosen the date or status portions.
_HISTORY_ATTRIB_RE = re.compile(
    r"^-\s+(?:\d{4}-\d{2}-\d{2})\s+(?P<status>\S+)\s+\((?P<actor>.*?)\)\s*:\s*(?P<msg>.*)$"
)
# The generic machine-default actor(s) the attribution lint rejects (pinned narrowly per OQ; do NOT
# expand to bare tool/human names like `Antigravity`/`maintainer`). Targets ONLY the `aw set` default.
_GENERIC_ACTORS: FrozenSet[str] = frozenset(("aw set", "aw set, --by-human"))


def _structural_lines(
    text: str, *, lines: Optional[List[str]] = None
) -> List[Tuple[int, str]]:
    """Yield (1-based line number, line) for lines OUTSIDE fenced code, indented code, actual YAML
    front matter, and block quotes. This is what structural checks see (spec Section 4.1)."""
    out: List[Tuple[int, str]] = []
    if lines is None:
        lines = text.splitlines()
    fence_char = ""
    fence_len = 0
    # YAML front matter: only if the very first line is exactly '---'.
    idx = 0
    n = len(lines)
    if n and lines[0].strip() == "---":
        # skip to the closing '---'
        idx = 1
        while idx < n and lines[idx].strip() != "---":
            idx += 1
        idx += 1  # skip the closing fence
    has_fences = ("```" in text) or ("~~~" in text)
    if not has_fences:
        for i in range(idx, n):
            raw = lines[i]
            if not raw:
                out.append((i + 1, raw))
                continue
            ch0 = raw[0]
            if ch0 == "\t" or (ch0 == " " and raw.startswith("    ")):
                continue
            if ch0 == ">" or (ch0 == " " and raw.lstrip().startswith(">")):
                continue
            out.append((i + 1, raw))
        return out
    for i in range(idx, n):
        raw = lines[i]
        lineno = i + 1
        if "`" in raw or "~" in raw:
            fence_char, fence_len, is_delim = _fence_step(raw, fence_char, fence_len)
            if is_delim:
                continue
        if fence_char:
            continue
        if raw:
            ch0 = raw[0]
            if ch0 == "\t" or (ch0 == " " and raw.startswith("    ")):
                # indented code block (4 spaces / tab) - excluded from structure, but indented
                # sub-fields of a leaf use 2 spaces so they are NOT excluded here.
                continue
            if ch0 == ">" or (ch0 == " " and raw.lstrip().startswith(">")):
                continue  # block quote
        out.append((lineno, raw))
    return out


_STATE_FIELD_TO_META: Tuple[Tuple[str, str], ...] = (
    ("plan_role", "Kind"),
    ("author", "Author"),
    ("highest_e_allocated", S.META_WATERMARK),
    ("approval", S.META_APPROVAL),
    ("scope_paths", S.META_SCOPE_PATHS),
    ("item_dependencies", S.META_ITEM_DEPENDENCIES),
    ("blocks_release", S.META_BLOCKS_RELEASE),
    ("from_backlog", S.META_FROM_BACKLOG),
    ("from_spec", S.META_FROM_SPEC),
    ("graduated_to", S.META_GRADUATED_TO),
    ("priority", S.META_PRIORITY),
    ("work_kind", S.META_WORK_KIND),
    ("readiness", S.META_READINESS),
    ("coverage", S.META_COVERAGE),
    ("coverage_fingerprint", S.META_COVERAGE_FINGERPRINT),
    ("coverage_checked", S.META_COVERAGE_CHECKED),
    ("attended", S.META_ATTENDED),
    ("main_checkout", S.META_MAIN_CHECKOUT),
    ("local_inputs", S.META_LOCAL_INPUTS),
    ("review_depth", S.META_REVIEW_DEPTH),
    ("short_description", S.META_SHORT_DESCRIPTION),
    ("pipeline", S.META_PIPELINE),
)

_COMPACT_DATE_RE = re.compile(r"^(\d{4})(\d{2})(\d{2})$")
_FILENAME_DATE_PREFIX_RE = re.compile(r"^(\d{4})(\d{2})(\d{2})(?:[-_.]|$)")
_YAML_MIRROR_KEY_RE = re.compile(r"^(id|status)\s*:\s*(.*)$")


def _has_yaml_mirror(text: str) -> bool:
    """True when ``text`` opens with a YAML front-matter block carrying ``id`` or ``status``."""
    lines = (text or "").splitlines()
    if not lines or lines[0].strip() != "---":
        return False
    has_key = False
    for line in lines[1:]:
        if line.strip() == "---":
            return has_key
        if _YAML_MIRROR_KEY_RE.match(line.strip()):
            has_key = True
    return False


def _normalize_date_candidate(raw: Any) -> Optional[str]:
    """Normalize a date string (converting compact ``YYYYMMDD`` to ``YYYY-MM-DD``), or None."""
    if raw is None:
        return None
    s = str(raw).strip()
    if not s:
        return None
    m = _COMPACT_DATE_RE.match(s)
    if m:
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
    return s


def _date_from_filename(raw_path: Any) -> Optional[str]:
    """Extract a leading ``YYYYMMDD`` filename prefix formatted as ``YYYY-MM-DD``, or None."""
    if raw_path is None:
        return None
    name = Path(str(raw_path)).name
    m = _FILENAME_DATE_PREFIX_RE.match(name)
    if not m:
        return None
    return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"


def _resolve_state_date(
    state: Optional[Any], *, path: Optional[Path] = None
) -> Optional[str]:
    """Resolve a plan's logical ``Date`` from ``artifact_meta.State`` and optional ``path``.

    Fallback order (post-cutover plans carry no ``created_day`` or ``filename_date``):
    ``state.created_day`` -> ``state.fields.get("date")`` -> ``state.filename_date`` ->
    filename ``YYYYMMDD`` prefix from ``state.path`` or ``path`` -> ``state.created_at[:10]``.
    """
    if state is None:
        return _date_from_filename(path)
    cand = _normalize_date_candidate(getattr(state, "created_day", None))
    if cand is not None:
        return cand
    st_fields = getattr(state, "fields", None)
    if isinstance(st_fields, dict):
        cand = _normalize_date_candidate(st_fields.get("date"))
        if cand is not None:
            return cand
    cand = _normalize_date_candidate(getattr(state, "filename_date", None))
    if cand is not None:
        return cand
    cand = _date_from_filename(getattr(state, "path", None))
    if cand is not None:
        return cand
    cand = _date_from_filename(path)
    if cand is not None:
        return cand
    created_at = getattr(state, "created_at", None)
    if isinstance(created_at, str):
        s = created_at.strip()
        if len(s) >= 10:
            return s[:10]
    return None


def _format_dep_entry(entry: Any) -> str:
    """Format one structured ``item_dependencies`` edge dict or token as canonical edge text."""
    if isinstance(entry, dict):
        raw = entry.get("raw")
        if raw:
            return str(raw)
        cond = entry.get("condition")
        tid6 = entry.get("target_id6")
        ttype = entry.get("target_type")
        req_st = entry.get("required_status")
        if cond == "executed" and tid6:
            return f"executed:{tid6}"
        if cond == "exists" and ttype and tid6:
            return f"exists:{ttype}:{tid6}"
        if cond == "state" and ttype and req_st and tid6:
            return f"state:{ttype}:{req_st}:{tid6}"
    return str(entry)


def _format_state_meta_value(
    st_key: str, val: Any, st_fields: Dict[str, Any]
) -> Optional[str]:
    """Convert a ``State.fields`` value to its logical metadata string, or None when absent."""
    if st_key == "item_dependencies":
        if val is None:
            dep_decl = st_fields.get("dependency_declaration")
            if dep_decl in (S.ITEM_DEPENDENCIES_NONE, S.ITEM_DEPENDENCIES_UNRESOLVED):
                return str(dep_decl)
            return None
        if isinstance(val, list):
            if not val:
                dep_decl = st_fields.get("dependency_declaration")
                if dep_decl in (
                    S.ITEM_DEPENDENCIES_NONE,
                    S.ITEM_DEPENDENCIES_UNRESOLVED,
                ):
                    return str(dep_decl)
                return ""
            return ", ".join(_format_dep_entry(x) for x in val)
        if isinstance(val, str):
            return val
        return str(val)
    if val is None:
        return None
    if isinstance(val, str):
        return val
    if isinstance(val, list):
        return ", ".join(str(x) for x in val)
    return str(val)


def _extract_body_section_text(
    struct: Sequence[Tuple[int, str]], heading_title: str
) -> Optional[str]:
    """Return joined non-empty structural lines under ``## <heading_title>``, or None."""
    collecting = False
    collected: List[str] = []
    for _lineno, raw in struct:
        mh = _H2_RE.match(raw)
        if mh:
            if collecting:
                break
            if mh.group(1).strip() == heading_title:
                collecting = True
            continue
        if collecting:
            stripped = raw.strip()
            if stripped:
                collected.append(stripped)
    if not collected:
        return None
    return " ".join(collected)


def _parse_metadata_slice(
    meta_slice: Sequence[str],
) -> Tuple[Dict[str, str], List[S.MetaError]]:
    """Single Phase-B call site for ``artifact_meta.parse_metadata_block``.

    Supplies line-level ``meta_errors`` (duplicate/unknown field diagnostics IPD-M102/M103) and
    non-registry schema fields (Date, Concern, Scope, Quarantine*, Highest E allocated), which
    ``artifact_meta.State`` does not carry.
    """
    from agent_workflows import artifact_meta as _meta

    return _meta.parse_metadata_block(meta_slice)


def _overlay_state_into_meta_fields(
    meta_fields: Dict[str, str],
    state: Any,
    *,
    authoritative_keys_only: bool = False,
    allow_yaml_mirror: bool = False,
    path: Optional[Path] = None,
) -> Dict[str, str]:
    """Overlay ``artifact_meta.State`` fields onto parsed ``meta_fields``.

    When ``authoritative_keys_only`` is True (in-memory ``read_text`` fallback), only keys
    already recognized in the fence-aware structural metadata slice are overwritten so fenced
    or YAML-front-matter bullets cannot leak into structure — except that when
    ``allow_yaml_mirror`` is True (a post-cutover YAML front-matter mirror with no bullet block),
    the two-key mirror's ``id`` and ``status`` are overlaid. For a tracked cached ``State`` or
    an explicit caller-supplied ``State``, all non-None fields carried by ``state`` apply.
    """
    if state is None:
        return meta_fields
    out = dict(meta_fields)
    st_fields = getattr(state, "fields", None)
    if not isinstance(st_fields, dict):
        st_fields = {}

    for st_key, meta_key in _STATE_FIELD_TO_META:
        if authoritative_keys_only and meta_key not in out:
            continue
        val = st_fields.get(st_key)
        formatted = _format_state_meta_value(st_key, val, st_fields)
        if formatted is None:
            continue
        out[meta_key] = formatted

    raw_status = getattr(state, "legacy_raw_status", None)
    if raw_status is None:
        raw_status = getattr(state, "status", None)
    if raw_status is not None and (
        not authoritative_keys_only or allow_yaml_mirror or "Status" in out
    ):
        out["Status"] = str(raw_status)

    st_id6 = getattr(state, "id6", None)
    if st_id6 and not getattr(state, "id_derived", False):
        if not authoritative_keys_only or allow_yaml_mirror or "Id" in out:
            if "Id" not in out or S._core.is_valid_artifact_id(out["Id"].strip()):
                out["Id"] = str(st_id6)

    if not authoritative_keys_only:
        resolved_date = _resolve_state_date(state, path=path)
        if resolved_date is not None:
            out["Date"] = resolved_date
        raw_set = getattr(state, "legacy_raw_set", None)
        if "Set" not in out:
            if raw_set is not None:
                out["Set"] = str(raw_set)
            elif not meta_fields:
                set_val = getattr(state, "set_id", None)
                if set_val is None:
                    set_val = st_fields.get("set")
                if set_val is not None and str(set_val).strip():
                    out["Set"] = str(set_val)
        if "Order" not in out and not meta_fields:
            ord_val = getattr(state, "order_nn", None)
            if ord_val is None:
                ord_val = st_fields.get("order")
            if ord_val is not None:
                out["Order"] = str(ord_val)
    return out


def _meta_context_and_state_map(
    repo_root: Path,
) -> Tuple[Optional[Any], Dict[Path, Any]]:
    """Return ``(project_context, resolved_path -> State)`` for plans in ``repo_root``."""
    from agent_workflows import artifact_meta as _meta
    from agent_workflows import selectors as _selectors

    repo_root = Path(repo_root)
    scan_cache = _selectors.current_scan_cache()
    raw_key = None
    cache_key = None
    if scan_cache is not None:
        if repo_root.is_absolute():
            raw_key = (
                "ipd_lint._meta_context_and_state_map_raw",
                os.fspath(repo_root),
            )
            if raw_key in scan_cache:
                return scan_cache[raw_key]
        try:
            cache_key = (
                "ipd_lint._meta_context_and_state_map",
                str(repo_root.resolve()),
            )
            if cache_key in scan_cache:
                cached = scan_cache[cache_key]
                if raw_key is not None:
                    scan_cache[raw_key] = cached
                return cached
        except OSError:
            cache_key = None

    ctx = _meta.legacy_context(repo_root)
    records_root = Path(ctx.logical_roots["records"])
    scan_repo = _meta._scan_repo_root(ctx, records_root)
    has_tree = records_root.is_dir() or (
        scan_repo is not None
        and (
            (scan_repo / ".aw" / "records").is_dir() or (scan_repo / ".agents").is_dir()
        )
    )
    if not has_tree:
        result: Tuple[Optional[Any], Dict[Path, Any]] = (ctx, {})
        if scan_cache is not None:
            if cache_key is not None:
                scan_cache[cache_key] = result
            if raw_key is not None:
                scan_cache[raw_key] = result
        return result

    out: Dict[Path, Any] = {}
    records_root_res = records_root.resolve()
    scan_repo_res = scan_repo.resolve() if scan_repo is not None else None
    with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
        res = _meta.query(type="ipd", project_context=ctx, include_fields=True)
        for st in res.rows:
            if not st.path or not st.id6:
                continue
            try:
                if (
                    st.path.startswith("@repo/")
                    and scan_repo_res is not None
                    and "/../" not in st.path
                    and not st.path.endswith("/..")
                ):
                    cand = scan_repo_res / st.path[6:]
                    resolved_p = cand.resolve() if cand.is_symlink() else cand
                elif (
                    not st.path.startswith("@repo/")
                    and not st.path.startswith("..")
                    and not st.path.startswith("/")
                    and "/../" not in st.path
                ):
                    cand = records_root_res / st.path
                    resolved_p = cand.resolve() if cand.is_symlink() else cand
                else:
                    resolved_p = _meta.source_path(
                        st.path, records_root, scan_repo
                    ).resolve()
            except Exception:
                continue
            out[resolved_p] = st
    result = (ctx, out)
    if scan_cache is not None:
        if cache_key is not None:
            scan_cache[cache_key] = result
        if raw_key is not None:
            scan_cache[raw_key] = result
    return result


def _lookup_tracked_state(path: Path) -> Tuple[Optional[Any], Optional[Any]]:
    """Return ``(State, project_context)`` from ``artifact_meta`` for a tracked plan path."""
    try:
        resolved = path.resolve()
    except OSError:
        return None, None
    if not any(part in ("plans", ".aw", ".agents") for part in resolved.parts):
        return None, None
    try:
        repo_root = _plan_repo_root(resolved)
        ctx, state_map = _meta_context_and_state_map(repo_root)
        st = state_map.get(resolved)
        if st is not None:
            return st, ctx
        ctx_rec_res = (
            Path(ctx.logical_roots["records"]).resolve() if ctx is not None else None
        )
        for alt_records in (repo_root / ".aw" / "records", repo_root / "records"):
            if not alt_records.is_dir():
                continue
            alt_res = alt_records.resolve()
            if ctx_rec_res != alt_res and resolved.is_relative_to(alt_res):
                from agent_workflows import artifact_meta as _meta

                leg_ctx = _meta.legacy_context(repo_root)
                alt_ctx = type(
                    "_AltRecordsPlanCtx",
                    (),
                    {
                        "logical_roots": {
                            **leg_ctx.logical_roots,
                            "records": str(alt_res),
                        },
                        "physical_classes": getattr(leg_ctx, "physical_classes", {}),
                        "repo_root": getattr(leg_ctx, "repo_root", repo_root.resolve()),
                        "target_repo": getattr(leg_ctx, "target_repo", None),
                    },
                )()
                with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
                    res = _meta.query(
                        type="ipd", project_context=alt_ctx, include_fields=True
                    )
                    for cand_st in res.rows:
                        if not cand_st.path or not cand_st.id6:
                            continue
                        try:
                            cand_p = _meta.source_path(
                                cand_st.path, alt_res, repo_root.resolve()
                            ).resolve()
                        except Exception:
                            continue
                        if cand_p == resolved:
                            return cand_st, alt_ctx
    except Exception:
        return None, None
    return None, None


def parse_meta_fields(text: str) -> Dict[str, str]:
    """Parse only the top metadata block (between H1 and first H2), fence-aware.

    Produces the exact same ``meta_fields`` dict as ``parse(text).meta_fields`` without
    scanning the document body past the first H2 heading.
    """
    lines = (text or "").splitlines()
    fence_char = ""
    fence_len = 0
    idx = 0
    n = len(lines)
    if n and lines[0].strip() == "---":
        idx = 1
        while idx < n and lines[idx].strip() != "---":
            idx += 1
        idx += 1
    meta_slice: List[str] = []
    seen_h1 = False
    for i in range(idx, n):
        raw = lines[i]
        if "`" in raw or "~" in raw:
            fence_char, fence_len, is_delim = _fence_step(raw, fence_char, fence_len)
            if is_delim:
                continue
        if fence_char:
            continue
        if raw.startswith("    ") or raw.startswith("\t"):
            continue
        if raw.lstrip().startswith(">"):
            continue
        if not seen_h1:
            if _H1_RE.match(raw):
                seen_h1 = True
            continue
        if _H2_RE.match(raw):
            break
        meta_slice.append(raw)
    meta_fields, _meta_errors = _parse_metadata_slice(meta_slice)
    return meta_fields


def parse(
    text: str,
    *,
    state: Optional[Any] = None,
    _state_from_read_text: bool = False,
    path: Optional[Path] = None,
) -> ParsedDoc:
    """Parse an IPD into its structural pieces, fence-aware. Never raises on ordinary content."""
    src = text or ""
    raw_lines = src.splitlines()
    struct = _structural_lines(src, lines=raw_lines)
    title = ""
    h2: List[H2] = []
    # Metadata block: contiguous "- Field:" bullet lines after the H1, before the first H2.
    meta_slice: List[str] = []
    seen_h1 = False
    for _lineno, raw in struct:
        if not seen_h1:
            if raw.startswith("# "):
                m1 = _H1_RE.match(raw)
                if m1:
                    title = m1.group(1).strip()
                    seen_h1 = True
            continue
        if raw.startswith("## ") and _H2_RE.match(raw):
            break
        meta_slice.append(raw)
    raw_meta_fields, meta_errors = _parse_metadata_slice(meta_slice)
    has_bullets = bool(raw_meta_fields)
    has_yaml_mirror = _has_yaml_mirror(text)
    allow_yaml_mirror = (not has_bullets) and has_yaml_mirror
    is_log_format = (not has_bullets) and (
        (state is not None and not _state_from_read_text) or has_yaml_mirror
    )
    meta_fields = raw_meta_fields
    if state is not None:
        meta_fields = _overlay_state_into_meta_fields(
            raw_meta_fields,
            state,
            authoritative_keys_only=_state_from_read_text,
            allow_yaml_mirror=allow_yaml_mirror,
            path=path,
        )
    # Extract optional post-cutover ## Concern / ## Scope body sections AFTER State overlay
    # so `raw_meta_fields` remains empty during overlay and Set/Order overlay from
    # state.set_id / state.order_nn stays intact.
    if not has_bullets:
        for section_name in ("Concern", "Scope"):
            if section_name not in meta_fields:
                body_val = _extract_body_section_text(struct, section_name)
                if body_val is not None:
                    meta_fields[section_name] = body_val

    # Walk leaves within the execution + validation sections (identified by H2 title).
    exec_title = S.H_EXECUTION
    valid_titles = frozenset((S.H_VALIDATION_CHILD, S.H_VALIDATION_ORCH))
    leaf_sections = frozenset((exec_title, S.H_VALIDATION_CHILD, S.H_VALIDATION_ORCH))
    oq_h2 = S.H_OPEN_QUESTIONS
    gate_h2 = S.H_APPROVAL_GATE
    exec_leaves: List[Leaf] = []
    valid_leaves: List[Leaf] = []
    exec_task_groups = 0
    open_questions: List[Dict[str, str]] = []
    from agent_workflows import artifact_meta as _meta

    size_assessment: Optional[str] = None
    history_lines: List[Tuple[int, str]] = _meta.history_section_lines(src)
    gate_lines: List[Tuple[int, str]] = []

    current_h2 = ""
    current_leaf: Optional[Leaf] = None
    cur_fields: Dict[str, str] = {}
    pending_oq: Optional[Dict[str, str]] = None

    def _flush_leaf():
        nonlocal current_leaf, cur_fields
        if current_leaf is not None:
            lf = current_leaf._replace(fields=dict(cur_fields))
            # Route by ENCLOSING SECTION, not by parsed kind, so a malformed leaf in a checklist
            # section is retained (kind "other") and flagged by the id-family check (spec 5.5).
            if lf.section == exec_title:
                exec_leaves.append(lf)
            elif lf.section in valid_titles:
                valid_leaves.append(lf)
        current_leaf = None
        cur_fields = {}

    def _flush_oq():
        nonlocal pending_oq
        if pending_oq is not None:
            open_questions.append(pending_oq)
        pending_oq = None

    for lineno, raw in struct:
        if not raw:
            continue
        ch0 = raw[0]
        if ch0 == "#":
            if raw.startswith("## "):
                mh = _H2_RE.match(raw)
                if mh:
                    _flush_leaf()
                    _flush_oq()
                    h2_title = mh.group(1).strip()
                    h2.append(H2(h2_title, lineno))
                    current_h2 = h2_title
                    continue
            elif raw.startswith("### "):
                mh3 = _H3_RE.match(raw)
                if mh3:
                    _flush_leaf()
                    if current_h2 == exec_title and mh3.group(
                        1
                    ).strip().lower().startswith("task group"):
                        exec_task_groups += 1
                    # Open-question H3 (OQ-NN:)
                    if current_h2 == oq_h2:
                        _flush_oq()
                        moq = S.OQ_HEADING_RE.match(raw)
                        if moq:
                            pending_oq = {"id": moq.group(1), "line": str(lineno)}
                    continue
            continue
        # Leaf line.
        if ch0 == "-" and current_h2 in leaf_sections and raw.startswith("- ["):
            ml = _LEAF_RE.match(raw)
            if ml:
                _flush_leaf()
                checked = ml.group(1) == "x"
                body = ml.group(2)
                if current_h2 == exec_title:
                    me = S.E_ROW_RE.match(raw)
                    if me:
                        ident = me.group(1)
                        current_leaf = Leaf(
                            "E", ident, checked, body, lineno, current_h2, {}, ""
                        )
                    else:
                        current_leaf = Leaf(
                            "other", "", checked, body, lineno, current_h2, {}, ""
                        )
                else:  # validation section
                    mv = S.V_ROW_RE.match(raw)
                    if mv:
                        current_leaf = Leaf(
                            "V",
                            mv.group(1),
                            checked,
                            body,
                            lineno,
                            current_h2,
                            {},
                            mv.group(2),
                        )
                    else:
                        current_leaf = Leaf(
                            "other", "", checked, body, lineno, current_h2, {}, ""
                        )
                cur_fields = {}
                continue
        # Indented sub-field of the current leaf.
        if current_leaf is not None and ch0.isspace():
            msf = _SUBFIELD_RE.match(raw)
            if msf:
                key = msf.group(1).strip()
                val = msf.group(2).strip()
                if key in _CONTINUATION_SUBFIELDS:
                    parent_indent = _indent_width(raw)
                    collected = [val] if val else []
                    fence_char = ""
                    fence_len = 0
                    for cont_raw in raw_lines[lineno:]:
                        if "`" in cont_raw or "~" in cont_raw:
                            fence_char, fence_len, is_delim = _fence_step(
                                cont_raw, fence_char, fence_len
                            )
                            if is_delim:
                                continue
                        if fence_char:
                            stripped = cont_raw.strip()
                            if stripped:
                                collected.append(stripped)
                            continue
                        stripped = cont_raw.strip()
                        if not stripped:
                            continue
                        if (
                            cont_raw[0].isspace()
                            and _SUBFIELD_RE.match(cont_raw)
                            and _indent_width(cont_raw) <= parent_indent
                        ):
                            break
                        if cont_raw.startswith("- [") or cont_raw.startswith("#"):
                            break
                        if not cont_raw[:1].isspace():
                            break
                        collected.append(stripped)
                    cur_fields[key] = " ".join(collected).strip()
                else:
                    cur_fields[key] = val
                continue
        # OQ sub-fields + size assessment (plain "- Field: value" bullets under their H2).
        if (current_h2 == oq_h2 and pending_oq is not None) or current_h2 == gate_h2:
            body_field = _body_field(raw)
            if body_field is not None:
                fld, val = body_field
                if current_h2 == oq_h2 and pending_oq is not None:
                    pending_oq[fld] = val
                elif current_h2 == gate_h2 and fld == "Size assessment":
                    size_assessment = val

    _flush_leaf()
    _flush_oq()

    lines = text.splitlines()
    gate_h2_idx = next(
        (i for i, h in enumerate(h2) if h.title == S.H_APPROVAL_GATE), None
    )
    if gate_h2_idx is not None:
        start_line = h2[gate_h2_idx].line
        end_line = (
            h2[gate_h2_idx + 1].line - 1 if gate_h2_idx + 1 < len(h2) else len(lines)
        )
        gate_lines = [(lno, lines[lno - 1]) for lno in range(start_line, end_line + 1)]

    return ParsedDoc(
        title=title,
        meta_fields=meta_fields,
        meta_errors=meta_errors,
        h2=h2,
        exec_leaves=exec_leaves,
        valid_leaves=valid_leaves,
        exec_task_groups=exec_task_groups,
        open_questions=open_questions,
        size_assessment=size_assessment,
        history_lines=history_lines,
        gate_lines=gate_lines,
        log_format=is_log_format,
    )


def leaf_action_blocks(text: str, leaves: Iterable[Leaf]) -> tuple[str, ...]:
    """Each leaf's full action text: its opening line plus every continuation line.

    Anchors on each leaf's 1-based ``Leaf.line`` and reads forward in ``text``, stopping at
    a blank line, the next leaf (``- [``), a heading (``#``), the first sub-field match
    (``_SUBFIELD_RE``), or any non-indented line.

    Indented ``- Key: value`` sub-fields and checkbox marks are excluded structurally:
    the leaf's opening line text comes from ``Leaf.text`` (which strips the checkbox and
    ident), and continuation lines stop before sub-fields.

    Generalized over any leaf list (E leaves, V leaves, etc.) so both the execution and
    validation requirements consume one definition of where an action ends.
    """
    raw_text = text or ""
    lines = raw_text.splitlines()
    blocks: list[str] = []
    for leaf in leaves:
        collected = [leaf.text.strip()]
        for raw in lines[leaf.line :]:
            stripped = raw.strip()
            if not stripped:
                break
            if raw.startswith("- [") or raw.startswith("#"):
                break
            if _SUBFIELD_RE.match(raw):
                break
            if not raw[:1].isspace():
                break
            collected.append(stripped)
        body = " ".join(part for part in collected if part).strip()
        if body:
            blocks.append(body)
    return tuple(blocks)


def unattached_section_prose(text: str) -> dict[str, str]:
    """Return each `## ` section's unattached prose (belonging to no checklist item).

    Walks the fence-aware structural view (:func:`_structural_lines`), keys on :data:`_H2_RE`,
    and excludes:
      - any line matching :data:`_H3_RE`
      - any line matching :data:`_LEAF_RE` (a leaf's own opening line)
      - any line matching :data:`_SUBFIELD_RE`
      - any indented line following a checklist leaf, a subfield, a heading, or a blank line

    Indented continuation lines that immediately continue an unattached prose bullet or paragraph
    are joined with a space onto the preceding kept line in the section. This keeps hard-wrapped
    prose bullets intact (including child owner attributions) while remaining structurally disjoint
    from :func:`agent_workflows.runner_shared.e_item_action_blocks`, which captures only
    checklist leaves and their continuation lines.
    """
    struct = _structural_lines(text or "")
    sections: dict[str, list[str]] = {}
    current_h2: str | None = None
    in_prose = False

    for _lineno, raw in struct:
        mh = _H2_RE.match(raw)
        if mh:
            current_h2 = mh.group(1).strip()
            if current_h2 not in sections:
                sections[current_h2] = []
            in_prose = False
            continue

        if current_h2 is None:
            continue

        if not raw.strip():
            in_prose = False
            continue
        if _H3_RE.match(raw):
            in_prose = False
            continue
        if _LEAF_RE.match(raw):
            in_prose = False
            continue
        if _SUBFIELD_RE.match(raw):
            in_prose = False
            continue

        if raw[:1].isspace():
            if in_prose and sections[current_h2]:
                sections[current_h2][-1] = (
                    f"{sections[current_h2][-1].rstrip()} {raw.strip()}"
                )
            continue

        sections[current_h2].append(raw)
        in_prose = True

    return {title: "\n".join(lines) for title, lines in sections.items()}


# --------------------------------------------------------------------------------------
# Checks
# --------------------------------------------------------------------------------------


def _dir_of(path: Optional[Path]) -> Optional[str]:
    if path is None:
        return None
    parts = path.resolve().parts
    for anchor in _LD.LIFECYCLE_SUBDIRS["plans"]:
        if anchor in parts:
            return anchor
    return None


def check_metadata(doc: ParsedDoc, directory: Optional[str]) -> List[Diagnostic]:
    diags: List[Diagnostic] = []
    for me in doc.meta_errors:
        code = (
            C_META_DUP
            if me.message == "duplicate field"
            else (C_META_UNKNOWN if me.message == "unknown field" else C_META_FIELD)
        )
        diags.append(Diagnostic(0, 0, code, f"{me.field}: {me.message}"))
    for me in S.validate_metadata(
        doc.meta_fields,
        directory=directory,
        log_format=getattr(doc, "log_format", False),
    ):
        code = (
            C_META_MISSING
            if "missing" in me.message
            else (
                C_META_PATH
                if me.field == "Status" and "directory" in me.message
                # setidlen 90noc-joc23 E-05: route the schema's setid-length refusal to its OWN code
                # rather than letting it fall into the `IPD-M104` catch-all (see `C_SETID_LENGTH`).
                else (
                    C_SETID_LENGTH
                    if me.field == "Set" and "characters, over the" in me.message
                    else C_META_FIELD
                )
            )
        )
        diags.append(Diagnostic(0, 0, code, f"{me.field}: {me.message}"))
    # watermark vs present ids
    present: List[int] = []
    for leaf in doc.exec_leaves:
        suf = S.suffix_of(leaf.ident)
        if suf is not None:
            present.append(suf)
    wm_raw = doc.meta_fields.get(S.META_WATERMARK)
    wm = None
    if wm_raw is not None:
        try:
            wm = int(wm_raw)
        except ValueError:
            diags.append(
                Diagnostic(0, 0, C_WATERMARK, "Highest E allocated must be an integer")
            )
    werr = S.watermark_error(wm, present)
    if werr:
        diags.append(Diagnostic(0, 0, C_WATERMARK, werr))
    return diags


def _kind(doc: ParsedDoc) -> str:
    return doc.meta_fields.get("Kind", S.KIND_CHILD)


def check_headings(doc: ParsedDoc) -> List[Diagnostic]:
    diags: List[Diagnostic] = []
    kind = _kind(doc)
    expected = S.H2_ORDER_BY_KIND.get(kind)
    if expected is None:
        return diags  # unknown kind already flagged in metadata
    titles = [h.title for h in doc.h2]
    # presence + uniqueness
    for want in expected:
        cnt = titles.count(want)
        if cnt == 0:
            diags.append(
                Diagnostic(0, 0, C_HEADING_MISSING, f"required H2 missing: {want}")
            )
        elif cnt > 1:
            line = next((h.line for h in doc.h2 if h.title == want), 0)
            diags.append(Diagnostic(line, 1, C_HEADING_DUP, f"duplicate H2: {want}"))
    # order: the subsequence of expected headings must appear in the expected order
    present_expected = [t for t in titles if t in expected]
    if present_expected != [t for t in expected if t in titles]:
        diags.append(
            Diagnostic(
                0,
                0,
                C_HEADING_ORDER,
                f"H2 headings are out of canonical order for kind {kind}",
            )
        )
    # execution immediately after Goal; validation immediately before gate
    if S.H_GOAL in titles and S.H_EXECUTION in titles:
        gi = titles.index(S.H_GOAL)
        if not (gi + 1 < len(titles) and titles[gi + 1] == S.H_EXECUTION):
            line = next((h.line for h in doc.h2 if h.title == S.H_EXECUTION), 0)
            diags.append(
                Diagnostic(
                    line,
                    1,
                    C_EXEC_PLACEMENT,
                    "execution checklist must be the H2 immediately after Goal",
                )
            )
    vtitle = S.VALIDATION_HEADING_BY_KIND.get(kind)
    if vtitle in titles and S.H_APPROVAL_GATE in titles:
        ai = titles.index(S.H_APPROVAL_GATE)
        if not (ai - 1 >= 0 and titles[ai - 1] == vtitle):
            line = next((h.line for h in doc.h2 if h.title == vtitle), 0)
            diags.append(
                Diagnostic(
                    line,
                    1,
                    C_VALID_PLACEMENT,
                    "validation checklist must be the H2 immediately before the approval gate",
                )
            )
    return diags


def check_ids_and_bijection(doc: ParsedDoc) -> List[Diagnostic]:
    diags: List[Diagnostic] = []
    # id family per section + grammar + uniqueness
    e_ids: List[str] = []
    seen_e = set()
    for lf in doc.exec_leaves:
        if lf.kind == "other" or not S.E_ID_STRICT.match(lf.ident):
            diags.append(
                Diagnostic(
                    lf.line,
                    1,
                    C_ID_FAMILY,
                    "execution-section leaf must be a valid E-* item",
                )
            )
            continue
        if lf.ident in seen_e:
            diags.append(
                Diagnostic(
                    lf.line,
                    1,
                    C_ID_GRAMMAR,
                    f"duplicate execution id {lf.ident}",
                )
            )
        seen_e.add(lf.ident)
        e_ids.append(lf.ident)
    v_targets: Dict[str, str] = {}
    seen_v = set()
    for lf in doc.valid_leaves:
        if lf.kind == "other" or not S.V_ID_STRICT.match(lf.ident):
            diags.append(
                Diagnostic(
                    lf.line,
                    1,
                    C_ID_FAMILY,
                    "validation-section leaf must be a valid V-* item",
                )
            )
            continue
        if lf.ident in seen_v:
            diags.append(
                Diagnostic(
                    lf.line,
                    1,
                    C_ID_GRAMMAR,
                    f"duplicate validation id {lf.ident}",
                )
            )
        seen_v.add(lf.ident)
        v_targets[lf.ident] = lf.target
    for err in S.bijection_errors(e_ids, v_targets):
        diags.append(Diagnostic(0, 0, C_BIJECTION, err))
    # dependencies
    edges: Dict[str, List[str]] = {}
    for lf in doc.exec_leaves:
        if lf.kind != "E":
            continue
        dep_raw = lf.fields.get("Depends on", "none")
        deps, derr = S.parse_depends_on(dep_raw)
        if derr:
            diags.append(Diagnostic(lf.line, 1, C_DEPENDS, f"{lf.ident}: {derr}"))
        edges[lf.ident] = deps
    for err in S.dependency_errors(edges):
        diags.append(Diagnostic(0, 0, C_DEPENDS, err))
    return diags


def check_states(doc: ParsedDoc) -> List[Diagnostic]:
    diags: List[Diagnostic] = []
    exec_by_suffix: Dict[Optional[int], str] = {}
    for lf in doc.exec_leaves:
        if lf.kind != "E":
            continue
        state = lf.fields.get("Execution state", "")
        has_note = bool(lf.fields.get("Execution note", "").strip())
        err = S.execution_row_error(state, lf.checked, has_note)
        if err:
            diags.append(Diagnostic(lf.line, 1, C_EXEC_STATE, f"{lf.ident}: {err}"))
        exec_by_suffix[S.suffix_of(lf.ident)] = state
    for lf in doc.valid_leaves:
        if lf.kind != "V":
            continue
        result = lf.fields.get("Result", "")
        observed_nonempty = bool(lf.fields.get("Observed evidence", "").strip())
        err = S.validation_row_error(result, lf.checked, observed_nonempty)
        if err:
            diags.append(Diagnostic(lf.line, 1, C_VALID_STATE, f"{lf.ident}: {err}"))
        # cross-state with the matching E
        ex_state = exec_by_suffix.get(S.suffix_of(lf.ident))
        if ex_state is not None:
            cerr = S.cross_state_error(ex_state, result)
            if cerr:
                diags.append(
                    Diagnostic(lf.line, 1, C_CROSS_STATE, f"{lf.ident}: {cerr}")
                )
    return diags


def check_gate_contract(doc: ParsedDoc) -> List[Diagnostic]:
    """Refuse a plan whose gate prescribes a hand-rolled terminal move (Order 66kib-qek79 E-05)."""
    if not doc.gate_lines:
        return []
    gate_text = "\n".join(raw for _, raw in doc.gate_lines)
    if "aw ipd finalize" in gate_text:
        return []
    pattern = r"\bgit\s+mv\b.*?(?:executed/|terminal\s+directory|status:\s*executed)"
    m = re.search(pattern, gate_text, re.IGNORECASE | re.DOTALL)
    if m:
        start_pos = m.start()
        prefix = gate_text[max(0, start_pos - 40) : start_pos].strip()
        if re.search(
            r"\b(?:never(?:\s+with(?:\s+a(?:\s+raw)?)?)?|not|in no case may you)\s*`?$",
            prefix,
            re.IGNORECASE,
        ):
            return []
        line_num = doc.gate_lines[0][0]
        for lno, raw in doc.gate_lines:
            if re.search(r"\bgit\s+mv\b", raw):
                line_num = lno
                break
        return [
            Diagnostic(
                line_num,
                1,
                C_GATE_HAND_ROLLED_MOVE,
                "approval gate must not prescribe a hand-rolled terminal move "
                "(`git mv` to `executed/`); run the transition via `aw ipd finalize` "
                "(or report results and let the runner finalize in a managed lane)",
            )
        ]
    return []


def _oq_label(oq: Mapping[str, Any]) -> str:
    """Render an open-question label, including its metadata log path for ``v2`` entries."""
    qid = str(oq.get("id", "OQ") or "OQ")
    if oq.get("format") == "v2":
        source_path = str(oq.get("source_path") or "").strip()
        if source_path:
            return f"{qid} ({source_path})"
    return qid


def check_open_questions_list(
    open_questions: Sequence[Mapping[str, Any]],
    *,
    enforce_v2: bool = False,
    plan_id: Optional[str] = None,
) -> List[Diagnostic]:
    """Run structural, blocking-open, and optional post-cutover ``v2`` checks over open questions."""
    diags: List[Diagnostic] = []
    id_hint = (str(plan_id).strip() if plan_id is not None else "") or "<id6>"
    if enforce_v2:
        from agent_workflows import open_questions as _oq
    else:
        _oq = None
    for oq in open_questions:
        blocking = str(oq.get("Blocking", ""))
        status = str(oq.get("Status", ""))
        has_rationale = bool(
            str(oq.get("Resolution or deferral rationale", "")).strip()
        )
        owner = str(oq.get("Owner", "")).strip()
        has_owner = bool(owner) and owner.lower() != "none"
        label = _oq_label(oq)
        try:
            line = int(oq.get("line", "0") or 0)
        except (TypeError, ValueError):
            line = 0
        if enforce_v2:
            fmt = str(oq.get("format") or "").strip().lower()
            if fmt != "v2":
                diags.append(
                    Diagnostic(
                        line,
                        1,
                        C_OQ_V2_REQUIRED,
                        f"{label}: legacy Markdown open-question block is not allowed on "
                        "post-cutover plans; record structured `aw.question/v2` open questions "
                        f"with `aw oq add {id_hint} --from-json <FILE|->` and remove the "
                        "Markdown `### OQ-*` block.",
                    )
                )
            if _oq is not None and _oq.is_non_human_oq_owner(owner):
                diags.append(
                    Diagnostic(
                        line,
                        1,
                        C_OQ_V2_REQUIRED,
                        f"{label}: non-human Owner '{owner}' is not allowed on post-cutover "
                        "plans; open questions belong to human decision-makers rather than "
                        "`executor`/`agent` implementation notes. Remove agent/executor notes "
                        "from Open questions or record a human-owned `aw.question/v2` question "
                        f"with `aw oq add {id_hint} --from-json <FILE|->`.",
                    )
                )
        err = S.open_question_error(blocking, status, has_rationale, has_owner)
        if err:
            diags.append(
                Diagnostic(
                    line,
                    1,
                    C_OQ,
                    "{0}: {1}".format(label, err),
                )
            )
        # askme: an UNRESOLVED BLOCKING question is refused at EVERY checkpoint, not only at
        # `pre-execution`. The narrow version was measured insufficient on 2026-09-08: plan `71kiv-tin73`
        # carried `Blocking: yes` / `Status: open` and a default `aw ipd lint` reported CONFORMING, so
        # an agent could author, hand over, and report a plan whose load-bearing question was never
        # put to the human. The question is the author's to ASK (`/aw-askme`), not to carry silently.
        #
        # SCOPED TO `Blocking: yes` DELIBERATELY, on the maintainer's ruling of 2026-09-08 after the
        # alternative was measured: 66 of 103 pending plans carry a NON-blocking open question, which
        # is the normal, healthy state of a plan in progress (a noted minor choice with a stated
        # lean). Firing on those would have declared the repository broken and would have forced an
        # agent to edit other agents' in-flight plans to get its own commit through. Only 14 plans
        # carry a blocking one, and those are exactly the cases where a real decision is being
        # skipped. Widening this to every open question needs a maintainer decision, not a tweak.
        #
        # The pre-execution checkpoint rule below is intentionally NOT removed: it is reached through
        # a different call path (`aw ipd begin`), and GUIDING_PRINCIPLES 6 prefers a redundant gate
        # over a gap when the two fire at different moments.
        elif blocking == "yes" and status == "open":
            diags.append(
                Diagnostic(
                    line,
                    1,
                    C_OQ,
                    "{0}: BLOCKING question is still 'open'. Ask the human and record the answer "
                    "(run `/aw-askme`, then set 'Status: resolved' with a rationale). If it does not "
                    "actually block, set 'Blocking: no'.".format(label),
                )
            )
    return diags


def check_open_questions(
    doc: ParsedDoc,
    *,
    enforce_v2: bool = False,
    plan_id: Optional[str] = None,
) -> List[Diagnostic]:
    return check_open_questions_list(
        doc.open_questions, enforce_v2=enforce_v2, plan_id=plan_id
    )


_INLINE_CODE_RE = re.compile(r"`[^`\n]*`")

# Targeted high-precision patterns for prose preconditions that disguise unresolved human
# decisions, Path A vs Path B branches, owner/counsel sign-offs, credentials/assets, or
# live interactive sessions as "stop immediately" gates while declaring No open questions.
_DISGUISED_OQ_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    (
        "branching-human-choice",
        re.compile(
            r"\b(?:path|option)\s+a\b.{0,220}\b(?:path|option)\s+b\b.{0,220}"
            r"\b(?:stop(?:\s+immediately)?|halt|abort|if\s+neither\b)",
            re.IGNORECASE | re.DOTALL,
        ),
    ),
    (
        "neither-provided-stop",
        re.compile(
            r"\bif\s+neither\s+(?:is|was|has\s+been)\s+"
            r"(?:provided|supplied|signed|selected|chosen|approved)\b.{0,80}\bstop\b",
            re.IGNORECASE | re.DOTALL,
        ),
    ),
    (
        "missing-owner-counsel-stop",
        re.compile(
            r"\b(?:if|unless)\s+(?:the\s+)?"
            r"(?:owner|counsel|legal|stakeholder)s?\b.{0,120}"
            r"\b(?:not\s+(?:supplied|provided|signed|authorized|selected|approved)"
            r"|absent|missing)\b.{0,80}\bstop(?:\s+immediately)?\b",
            re.IGNORECASE | re.DOTALL,
        ),
    ),
    (
        "without-signed-decision-stop",
        re.compile(
            r"\b(?:without|absent|missing)\s+(?:a\s+|an\s+|explicit\s+|dated\s+|written\s+)?"
            r"(?:signed\s+|written\s+)?(?:owner|counsel|legal|stakeholder)[-\s]"
            r"(?:signed\s+|supplied\s+|provided\s+)?(?:decisions?|sign-?offs?|authorizations?"
            r"|dispositions?|approvals?|credentials|assets|selections?|inputs?)"
            r".{0,80}\bstop(?:\s+immediately)?\b",
            re.IGNORECASE | re.DOTALL,
        ),
    ),
    (
        "awaiting-owner-disposition",
        re.compile(
            r"\b(?:awaiting|pending)\s+(?:explicit\s+|dated\s+|written\s+)?"
            r"(?:owner|counsel|legal|stakeholder)[-\s]"
            r"(?:signed\s+|supplied\s+|provided\s+)?"
            r"(?:dispositions?|sign-?offs?|authorizations?|decisions?|selections?|credentials|assets)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "execute-after-owner-otherwise-stop",
        re.compile(
            r"\bexecute\s+only\s+after\s+(?:explicit\s+|dated\s+|written\s+)?"
            r"(?:owner|counsel|legal|stakeholder)\b.{0,220}"
            r"\b(?:otherwise\s+stop|stop\s+immediately)\b",
            re.IGNORECASE | re.DOTALL,
        ),
    ),
    (
        "unmarked-interactive-session-stop",
        re.compile(
            r"\b(?:execute|run|perform)\s+(?:an?\s+)?(?:attended|interactive)\s+"
            r"(?:screen[-\s]reader|browser|login|sudo|desktop|keyboard)\s+"
            r"(?:pass|session|check)\b.{0,180}"
            r"\b(?:otherwise\s+stop|stop\s+immediately|risk\s+acceptance)\b",
            re.IGNORECASE | re.DOTALL,
        ),
    ),
)

_DISGUISED_OQ_SECTIONS: frozenset[str] = frozenset(
    {
        "goal",
        "detailed implementation checklist",
        "detailed implementation checklist (todo)",
        "approval and execution gate",
    }
)


def _strip_fences_and_inline_code(lines: List[Tuple[int, str]]) -> str:
    """Join section lines while stripping fenced blocks and inline backticks."""
    out: List[str] = []
    fence_char = ""
    fence_len = 0
    for _ln, raw in lines:
        if "`" in raw or "~" in raw:
            fence_char, fence_len, is_delim = _fence_step(raw, fence_char, fence_len)
            if is_delim:
                continue
        if fence_char:
            continue
        out.append(_INLINE_CODE_RE.sub(" ", raw))
    return "\n".join(out)


def _extract_disguised_oq_sections(
    text: str,
) -> List[Tuple[str, int, List[Tuple[int, str]]]]:
    """Return `(heading, start_line, [(line_no, line), ...])` for target H2 sections."""
    sections: List[Tuple[str, int, List[Tuple[int, str]]]] = []
    fence_char = ""
    fence_len = 0
    cur_name: Optional[str] = None
    cur_line = 0
    cur_buf: List[Tuple[int, str]] = []
    for idx, line in enumerate(text.splitlines(), 1):
        if "`" in line or "~" in line:
            fence_char, fence_len, is_delim = _fence_step(line, fence_char, fence_len)
            if is_delim:
                if cur_name is not None:
                    cur_buf.append((idx, line))
                continue
        if not fence_char:
            m_h2 = _H2_RE.match(line)
            if m_h2:
                if cur_name is not None:
                    sections.append((cur_name, cur_line, cur_buf))
                heading = m_h2.group(1).strip()
                if heading.lower() in _DISGUISED_OQ_SECTIONS:
                    cur_name = heading
                    cur_line = idx
                    cur_buf = []
                else:
                    cur_name = None
                    cur_buf = []
                continue
        if cur_name is not None:
            cur_buf.append((idx, line))
    if cur_name is not None:
        sections.append((cur_name, cur_line, cur_buf))
    return sections


def check_disguised_open_questions(
    doc: ParsedDoc,
    text: str,
    *,
    state: Any = None,
) -> List[Diagnostic]:
    """Flag prose-only stop-if-missing-human-input gates when no open OQ-* or attended: required exists.

    Enforces the blunt Open Question contract (`IPD-Q502`): unresolved pre-execution human
    decisions, choices (Path A vs Path B), sign-offs, or owner-supplied inputs MUST be declared
    as `- Blocking: yes` `OQ-*` items in `## Open questions`, and live interactive steps MUST be
    marked `--attended required`. Grandfathered before `DISGUISED_OQ_CUTOVER_DATE` and skipped
    on terminal dispositions.
    """
    status = (
        str(
            (getattr(state, "status", None) if state is not None else None)
            or doc.meta_fields.get("Status")
            or ""
        )
        .strip()
        .lower()
    )
    if status in ("executed", "superseded", "not-executed"):
        return []

    raw_date = (doc.meta_fields.get("Date") or "").strip()
    m_date = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", raw_date)
    if (
        m_date is not None
        and "{0}{1}{2}".format(*m_date.groups()) < DISGUISED_OQ_CUTOVER_DATE
    ):
        return []

    # If the plan carries Attended: required (in metadata log or body), it is explicitly marked.
    state_fields = getattr(state, "fields", None) if state is not None else None
    meta_attended = (
        str(state_fields.get("attended") or "").strip().lower()
        if isinstance(state_fields, dict)
        else ""
    )
    doc_attended = str(doc.meta_fields.get(S.META_ATTENDED) or "").strip().lower()
    if (
        meta_attended == S.ATTENDED_REQUIRED
        or doc_attended == S.ATTENDED_REQUIRED
        or S.plan_requires_attended(text)
    ):
        return []

    # If any open OQ-* item is already declared, human gating is already surfaced.
    has_open_oq = any(
        str(oq.get("Status") or "").strip().lower() == "open"
        for oq in (doc.open_questions or [])
    )
    if has_open_oq:
        return []

    id_hint = (
        str(
            (getattr(state, "id6", None) if state is not None else None)
            or doc.meta_fields.get("Id")
            or ""
        ).strip()
        or "<id6>"
    )
    diags: List[Diagnostic] = []
    for sec_name, sec_line, sec_lines in _extract_disguised_oq_sections(text):
        cleaned = _strip_fences_and_inline_code(sec_lines)
        if not cleaned.strip():
            continue
        for _pat_name, pat in _DISGUISED_OQ_PATTERNS:
            m = pat.search(cleaned)
            if m:
                snippet = re.sub(r"\s+", " ", m.group(0)).strip()
                if len(snippet) > 120:
                    snippet = snippet[:117] + "..."
                diags.append(
                    Diagnostic(
                        sec_line,
                        1,
                        C_DISGUISED_OQ,
                        f"disguised human gate in '## {sec_name}' while '## Open questions' has no "
                        f"open OQ-* items and 'Attended: required' is unset (matched: {snippet!r}). "
                        f"Declare each unresolved pre-execution human decision/input via "
                        f"`aw oq add {id_hint} --from-json <FILE|->` (`blocking: true`), or set "
                        "'--attended required' if execution requires a live human at the "
                        "keyboard/terminal/desktop.",
                    )
                )
                break
    return diags


def check_size(doc: ParsedDoc) -> List[Diagnostic]:
    diags: List[Diagnostic] = []
    e_count = sum(1 for lf in doc.exec_leaves if lf.kind == "E")
    warn = S.size_warning(doc.exec_task_groups, e_count)
    sa = doc.size_assessment
    if sa is not None and sa not in S.SIZE_ASSESSMENTS:
        diags.append(
            Diagnostic(
                0, 0, C_SIZE, "Size assessment must be 'standard' or 'exception'"
            )
        )
    if warn and sa == "standard":
        diags.append(
            Diagnostic(
                0,
                0,
                C_SIZE,
                "size thresholds exceeded but Size assessment is 'standard' (needs 'exception' + rationale)",
            )
        )
    return diags


C_FOLLOWABLE = "IPD-Z603"

#: Plans dated before this get no followability advisory (research `22weq-nix66`, 2026-11-08), so the
#: existing corpus is not suddenly covered in guidance it was never written against.
FOLLOWABLE_CUTOVER_DATE = "20261108"


def check_followability(doc: ParsedDoc) -> List[Diagnostic]:
    """Advisory guidance that a plan stay followable by a modest agent (spec Section 8.2).

    Maintainer ruling 2026-11-08: these are NOT caps. Each finding is an advisory (`IPD-Z603`), never
    a diagnostic, so it cannot change the disposition, the exit status, or any lifecycle gate. It
    names which of four signals fired: too many E-items, too many Scope-Paths, one E-item naming too
    many concrete units, and a V-item whose required evidence is only a suite-level pass.
    """
    raw = (doc.meta_fields.get("Date") or "").strip()
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", raw)
    if m is None or "{0}{1}{2}".format(*m.groups()) < FOLLOWABLE_CUTOVER_DATE:
        return []
    if (doc.meta_fields.get("Kind") or "").strip().lower() == "orchestrator":
        return []  # an orchestrator's items are CONFIRM checks, one per child, not work
    out: List[Diagnostic] = []
    e_leaves = [lf for lf in doc.exec_leaves if lf.kind == "E"]
    if len(e_leaves) > S.FOLLOWABLE_MAX_E_ITEMS:
        out.append(
            Diagnostic(
                0,
                0,
                C_FOLLOWABLE,
                f"plan has {len(e_leaves)} E-items (guidance: at most {S.FOLLOWABLE_MAX_E_ITEMS}); "
                "a plan a modest agent can hold in its head is easier to execute correctly. "
                "Consider splitting into more child plans",
            )
        )
    sp_raw = doc.meta_fields.get("Scope-Paths") or ""
    sp_n = S.countable_scope_paths([x for x in sp_raw.split(",")])
    if sp_n > S.FOLLOWABLE_MAX_SCOPE_PATHS:
        out.append(
            Diagnostic(
                0,
                0,
                C_FOLLOWABLE,
                f"plan declares {sp_n} work Scope-Paths (guidance: at most "
                f"{S.FOLLOWABLE_MAX_SCOPE_PATHS}); consider splitting by module family",
            )
        )
    for lf in e_leaves:
        n = S.count_named_units(lf.text)
        if n > S.FOLLOWABLE_MAX_UNITS_PER_ITEM:
            out.append(
                Diagnostic(
                    lf.line,
                    1,
                    C_FOLLOWABLE,
                    f"{lf.ident} names {n} distinct units (guidance: at most "
                    f"{S.FOLLOWABLE_MAX_UNITS_PER_ITEM}); one item should be one step, not a list",
                )
            )
    for lf in doc.valid_leaves:
        if lf.kind != "V":
            continue
        req = lf.fields.get("Required evidence", "")
        if S.evidence_names_no_unit(req):
            out.append(
                Diagnostic(
                    lf.line,
                    1,
                    C_FOLLOWABLE,
                    f"{lf.ident} asks only for a suite-level pass and names no unit; name each "
                    "unit it covers with its own check so a partly done item cannot pass",
                )
            )
    return out


def check_density(doc: ParsedDoc) -> List[Diagnostic]:
    """Advisory density check (spec Section 8.1, Order 07).

    Flags E-items whose action text appears to bundle multiple independent deliverables
    or test-surfaces. Does NOT affect the conformance disposition.
    """
    advisories: List[Diagnostic] = []
    for lf in doc.exec_leaves:
        if lf.kind != "E":
            continue
        reason = S.e_item_density_advisory(lf.text)
        if reason:
            advisories.append(
                Diagnostic(
                    lf.line,
                    1,
                    C_SIZE_DENSITY,
                    f"{lf.ident}: action text may bundle multiple concerns ({reason})",
                )
            )
    return advisories


# --------------------------------------------------------------------------------------
# Citation anchors (citeanchor `99sok-xoj73`; spec Section 10.2) - ADVISORY, date-gated
# --------------------------------------------------------------------------------------
#
# WHAT THIS RULE IS FOR. A citation of the form `somefile.py:897-905` is true only at the instant it
# is written, and the plan pipeline is deliberately longer than that instant: a plan is authored,
# reviewed (often twice), approved, and executed days later while other agents commit to the same
# files. By execution time the offset names different code.
#
# THE FAILURE IS SILENT MISDIRECTION, NOT A DANGLING POINTER, and that is why this rule keys on the
# anchor's FORM and never on whether the target resolves. A drifted offset almost never points at
# nothing; it points at OTHER, VALID, PLAUSIBLE-LOOKING code, so the executor reads the wrong
# construct and believes the plan described it. Measured on plan `42zuv-wuv57` before it executed: its
# cross-type citation landed on a `seen_ids` dictionary initialization instead of the branch it
# described, and its `doctor.py` citation landed on a BLANK LINE. Scanning the same corpus for
# PROVABLY dead citations found almost none, which is the symptom restated rather than reassurance.
#
# REVIEW CANNOT FIX THIS, which is why the check exists at all: `42zuv-wuv57` was reviewed twice and its
# own history records that every line number in it was measured at HEAD. That was TRUE when written.
#
# THE NAIVE FORM OF THIS TEST IS PROVABLY USELESS, and avoiding it is the substance of the
# implementation below. "Is there a backticked token on the same line?" was MEASURED over the whole
# pending corpus at HEAD 55324de2: only 3 of 2304 structural citations (0%) would flag, because a
# citation is nearly always written in backticks itself and a file path is itself a dotted token. That
# form cannot even flag the `42zuv-wuv57` cell this rule was written from. So the candidate-anchor set
# EXCLUDES (a) the matched citation text, (b) a backticked bare file path, and (c) a backticked bare
# line range (the filename-less continuation form, e.g. `:906-915`). What remains and counts as
# durable is a QUALIFIED IDENTIFIER (`module.function`, `Class.method`) or a QUOTED CONTENT STRING.
# Measured with that correction on the same corpus: 1078 of 2304 (47%) flag, the `42zuv-wuv57` Findings-row
# cell and its prose sentence BOTH flag, and its E-01 bullet correctly does NOT (it names
# `check_engine.check_collisions` beside the offset, the compliant (a)+(c) form).
#
# A MARKDOWN TABLE ROW IS JUDGED PER CELL, not per line, so one column's symbol cannot vouch for a
# bare offset several columns away. That is the same "symbol nearby" fallacy measured at 0% above,
# just at row scale; the `42zuv-wuv57` Findings row is the concrete case (its Evidence cell carries
# `check_collisions` while its Location cell carries only the bare offset).
#
# ADVISORY ONLY, NEVER GATING, for a reason this repository has already paid for: `check.setid-collision`
# shipped at `error` for behavior later ruled CORRECT, and backlog `68yig-zar56` records that a gate which
# false-positives trains agents to bypass it. A citation-form heuristic over prose WILL have false
# positives. Note `ipd_lint` does not call `artifact_core.drift_exit_code`; it reaches the same outcome
# by carrying a finding in `LintResult.advisories`, which never flips the disposition. Emit there.
_CITATION_SRC_EXT = (
    r"(?:py|md|json|jsonl|toml|sh|yml|yaml|txt|cfg|ini|lock|html|css|js|ts|tsx|rs|go"
    r"|c|h|cpp|java|sql)"
)
#: A `path/to/file.ext:123` or `path/to/file.ext:123-456` citation.
_CITATION_RE = re.compile(r"\b[\w./-]*[\w-]\." + _CITATION_SRC_EXT + r":\d+(?:-\d+)?\b")
#: Fast literal-dot prefilter for `_CITATION_RE` (avoids backtracking `\b[\w./-]*` on every prose word).
_CITATION_QUICK_RE = re.compile(r"\." + _CITATION_SRC_EXT + r":\d")
_BACKTICK_TOKEN_RE = re.compile(r"`([^`]+)`")
#: A backticked BARE line range (`:906-915`) - the filename-less continuation form. NOT an anchor.
_BARE_LINE_RANGE_RE = re.compile(r"^:\d+(?:-\d+)?$")
#: A backticked BARE file path (`check_engine.py`) with no offset and no symbol. NOT an anchor: it
#: names the file the citation already named.
_BARE_PATH_RE = re.compile(r"^[\w./-]*[\w-]\." + _CITATION_SRC_EXT + r"$")
#: A QUALIFIED identifier (`module.function`, `Class.method`, `pkg.mod.CONST`). IS an anchor.
_QUALIFIED_IDENT_RE = re.compile(r"^[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)+$")

#: citeanchor `99sok-xoj73` E-04. The authoring-date cutover: a plan dated BEFORE this is SUPPRESSED.
#:
#: The DATE MECHANISM is borrowed from `check_engine`'s durable-carrier rule (a module-level compact
#: `YYYYMMDD` constant plus a per-plan helper). Its SEVERITY LADDER is deliberately NOT borrowed.
#: `carrier_severity_for_plan` DOWNGRADES a pre-cutover plan to `info` and still EMITS the finding;
#: this rule is `info` in BOTH tiers, so a downgrade would be a no-op and the gate must SUPPRESS
#: instead - a pre-cutover plan yields NOTHING AT ALL. Do not "restore parity" with the carrier rule:
#: that would reintroduce roughly a thousand advisories on plans nobody is editing, and a diagnostic
#: that fires mostly on untouchable history is one every reader learns to skip, destroying the value
#: of the one finding that matters.
#:
#: SET STRICTLY AFTER THE NEWEST PLAN DATE PRESENT AT EXECUTION TIME, re-measured rather than
#: inherited. Measured over the 89 pending plans at HEAD 55324de2: the newest `- Date:` is
#: 2026-09-20, so `20260919` (the carrier constant's value, which this plan's review suggested) would
#: have fired on plans authored after that review. A later re-measurement must move this forward the
#: same way rather than assuming this value still holds.
#:
#: RE-MEASURED 2026-09-22 AND MOVED FORWARD, exactly as the paragraph above instructs. Five plans were
#: authored on 2026-09-21 (the orchestrator-coverage children `73car-tad86`, `75dus-puc97`, `62pih-vor50`, `89zez-zig66`
#: plus that day's other work), so the newest pending `- Date:` became `20260921` - EQUAL to this
#: constant, and the rule applies at `>=`, so the advisory was one day from firing on plans authored
#: before it existed. `tests/test_ipd_lint.py` asserts the constant is STRICTLY GREATER than the
#: newest plan date for that reason and caught it. Moved to `20260923` rather than `20260922` so a
#: plan authored later today does not immediately re-trip the same guard.
CITATION_ANCHOR_CUTOVER_DATE = "20260923"  # compact YYYYMMDD
#: citeanchor `56boy-yiv11` E-02. Proximity window (characters) for durable anchor association.
CITATION_ANCHOR_PROXIMITY_WINDOW = 80
CITATION_ANCHOR_WINDOW = CITATION_ANCHOR_PROXIMITY_WINDOW


def _citation_anchor_applies(
    doc: ParsedDoc,
    *,
    state: Optional[Any] = None,
    path: Optional[Path] = None,
) -> bool:
    """True when this plan is POST-cutover and therefore subject to the citation-anchor advisory.

    A plan with NO parseable `- Date:` is treated as PRE-cutover (suppressed). That direction is
    copied from the carrier precedent and for its stated reason: `IPD-M101` already owns the
    missing-`Date` complaint, so this rule must not invent a second consequence for the same defect.
    """
    raw = _resolve_state_date(state, path=path) if state is not None else None
    if not raw:
        raw = doc.meta_fields.get("Date")
    if not raw:
        return False
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", str(raw).strip())
    if m is None:
        return False
    return "{0}{1}{2}".format(*m.groups()) >= CITATION_ANCHOR_CUTOVER_DATE


_LIST_ITEM_RE = re.compile(r"^\s*(?:[-*+]|\d+[.)])(?:\s+|$)")


def _is_logical_unit_start(line: str) -> bool:
    """True if ``line`` starts a new logical unit (list item, table row, heading, or blank line)."""
    stripped = line.strip()
    if not stripped:
        return True
    if stripped.startswith("|"):
        return True
    if line.lstrip().startswith("#"):
        return True
    if _LIST_ITEM_RE.match(line):
        return True
    return False


def _group_logical_units(
    struct_lines: Iterable[Tuple[int, str]],
) -> List[Tuple[int, str]]:
    """Group structural lines into logical units (Set 60cux-muf15 56boy-yiv11 E-01).

    A new unit starts at a list-item marker, a table row (a line whose stripped form begins with a
    pipe), a heading, or a blank line; any other line continues the current unit.
    """
    units: List[Tuple[int, str]] = []
    curr_lines: List[str] = []
    curr_lineno: int = 0
    for lineno, line in struct_lines:
        if _is_logical_unit_start(line):
            if curr_lines:
                units.append((curr_lineno, "\n".join(curr_lines)))
                curr_lines = []
            curr_lineno = lineno
            if line.strip():
                curr_lines.append(line)
        else:
            if not curr_lines:
                curr_lineno = lineno
            curr_lines.append(line)
    if curr_lines:
        units.append((curr_lineno, "\n".join(curr_lines)))
    return units


def _citation_units(line: str) -> List[str]:
    """The text spans a citation is judged against: a table row's CELLS, else the whole line."""
    stripped = line.strip()
    if stripped.startswith("|"):
        return stripped.strip("|").split("|")
    return [line]


def _has_durable_anchor(
    unit: str,
    cit_start: Optional[int] = None,
    cit_end: Optional[int] = None,
    *,
    window: int = CITATION_ANCHOR_PROXIMITY_WINDOW,
) -> bool:
    """True when ``unit`` carries a durable anchor BESIDE its citation within ``window`` chars (spec Section 10.2)."""
    if "`" not in unit:
        return False
    if cit_start is None:
        m = _CITATION_RE.search(unit)
        if m is not None:
            cit_start, cit_end = m.start(), m.end()
    for m_tok in _BACKTICK_TOKEN_RE.finditer(unit):
        tok = m_tok.group(1).strip()
        if not tok:
            continue
        if ":" in tok and _CITATION_QUICK_RE.search(tok) and _CITATION_RE.search(tok):
            continue  # the citation itself is not evidence that the citation is anchored
        if tok[0] == ":" and _BARE_LINE_RANGE_RE.match(tok):
            continue  # `:906-915` - a second offset, not an anchor
        if "." in tok and _BARE_PATH_RE.match(tok):
            continue  # `check_engine.py` - names the file the citation already named
        is_anchor = False
        if any(ch.isspace() for ch in tok):
            is_anchor = True  # a quoted content string (Section 10.2 (b))
        elif "." in tok and _QUALIFIED_IDENT_RE.match(tok):
            is_anchor = True  # `module.function` / `Class.method` (Section 10.2 (a))
        if not is_anchor:
            continue
        if cit_start is not None and cit_end is not None and window is not None:
            tok_start = m_tok.start()
            tok_end = m_tok.end()
            dist = max(0, cit_start - tok_end, tok_start - cit_end)
            if dist > window:
                continue
        return True
    return False


def check_citation_anchors(
    doc: ParsedDoc,
    text: str,
    *,
    include_pre_cutover: bool = False,
    state: Optional[Any] = None,
    path: Optional[Path] = None,
) -> List[Diagnostic]:
    """Advisory: a code citation with no durable anchor beside it (spec Section 10.2, `IPD-C801`).

    Returns ADVISORY diagnostics only; the caller must place them in ``LintResult.advisories`` so the
    conformance disposition and process exit status are untouched.

    REUSES ``_structural_lines`` rather than re-implementing fence detection, which is what makes a
    citation inside a fenced block, an indented pasted traceback, YAML front matter, or a block quote
    exempt for free. Re-implementing it is how a rule starts flagging pasted diagnostics, whose
    offsets are the FACT being reported (the Section 10.2 line-as-subject exception).

    Judges citations against their LOGICAL unit (bullet plus indented continuations, via
    ``_group_logical_units``) within a proximity window (``CITATION_ANCHOR_PROXIMITY_WINDOW``),
    curing continuation-line false positives while ensuring candidate anchors accompany the citation.
    """
    if not include_pre_cutover and not _citation_anchor_applies(
        doc, state=state, path=path
    ):
        return []
    if ":" not in text or "." not in text or not _CITATION_QUICK_RE.search(text):
        return []
    out: List[Diagnostic] = []
    for lineno, unit_text in _group_logical_units(_structural_lines(text)):
        if ":" not in unit_text or "." not in unit_text:
            continue
        for unit in _citation_units(unit_text):
            if (
                ":" not in unit
                or "." not in unit
                or not _CITATION_QUICK_RE.search(unit)
            ):
                continue
            for m in _CITATION_RE.finditer(unit):
                if _has_durable_anchor(unit, m.start(), m.end()):
                    continue
                line_offset = unit[: m.start()].count("\n")
                out.append(
                    Diagnostic(
                        lineno + line_offset,
                        1,
                        C_CITATION_ANCHOR,
                        "citation '{0}' has no durable anchor: name the SYMBOL "
                        "(`module.function`) or quote a unique content string, and keep the line "
                        "number only as a trailing convenience. A bare offset expires before this "
                        "plan executes and then misdirects the executor to unrelated valid code. "
                        "Exempt: a line number that is itself the subject (a quoted diagnostic or "
                        "grep output).".format(m.group(0)),
                    )
                )
    return out


def check_prose_dashes(text: str) -> List[Diagnostic]:
    """Emit one IPD-C802 advisory per em or en dash in authored prose (spec 26suj-qic41 R-07)."""
    from agent_workflows import prose_dash

    dashes = prose_dash.find_prose_dashes(text)
    out: List[Diagnostic] = []
    for line, col, ch in dashes:
        ch_name = "em dash (U+2014)" if ch == "\u2014" else "en dash (U+2013)"
        out.append(
            Diagnostic(
                line,
                col,
                C_PROSE_DASH,
                f"prose contains {ch_name}; em and en dashes in authored prose are non-blocking advisories ({C_PROSE_DASH}, spec 26suj-qic41 R-07)",
            )
        )
    return out


# rdattest: `- Readiness:` is a REVIEW OUTPUT, not an authoring field, and this rule is the only thing
# that says so mechanically.
#
# THE FAILURE THIS EXISTS TO STOP, observed 2026-09-06 and committed before the maintainer caught it:
# an agent authoring a fresh plan Set wrote `- Readiness: go-pending-approval` into all four plans at
# AUTHORING TIME, having never run a review. `plan_readiness.is_plan_review_approved` consults the
# FIELD FIRST and only falls back to parsing the workflow history when the field is ABSENT, so those
# four plans asserted "review has cleared this plan" and the predicate returned True for every one of
# them. Under `aw <host> run ... --full-auto` that predicate is what flips a reviewed plan to approved
# and its queue action to `execute` in the same run (the host drivers' auto-approve sites, which call
# the shared predicate), so a hand-typed field could have carried unreviewed plans into execution.
# NOTE this module deliberately does NOT name or import any driver module: an anti-divergence guard
# (`tests/test_runner_item_dependencies.py::AntiDivergenceGuardTests` was deleted in `19313eed`; no live
# guard currently asserts this) required the shared rule modules to stay ignorant of the runner, and it
# correctly caught an earlier draft of this comment.
#
# WHY THE EXISTING CHECKS DID NOT CATCH IT: `ipd_schema.validate_metadata` validates the VOCABULARY
# (an out-of-enum value is IPD-M104) and `aw ipd scaffold` correctly omits the field entirely, so a
# fabricated but well-spelled value passed every gate. The vocabulary was policed; the PROVENANCE was
# not. `plan-review.md` calls the field "REQUIRED output of the review", but that instruction only
# reaches an agent that is running a review, never one that is authoring.
#
# THE RULE: if `- Readiness:` is present, the plan's own `## Workflow history` must contain evidence
# that a review produced it. Absence of the field is SILENT and remains the correct authoring state
# (the field is optional, and absence makes the predicate fall back to prose and fail closed).
#
# DELIBERATELY EVIDENCE-BASED, NOT AUTHORSHIP-BASED: it would be tempting to key this on `Status`
# (e.g. "only a reviewed plan may carry Readiness"), but a review legitimately writes the field in the
# SAME pass that sets `reviewed`, and a review can leave a plan at `to-review` with a recorded NO-GO
# readiness. Keying on the history evidence admits both (including historical `plan-review-long`
# entries from before retirement, and the current `/aw-plan-review` form) while still refusing a value with nothing behind it.
_REVIEW_EVIDENCE_RE = re.compile(
    r"(?i)\b(?:/?(?:aw-)?plan-review(?:-long)?\b|APPROVE\b|NO-GO\b|REJECT\b)"
)


def check_readiness_attestation(
    doc: ParsedDoc,
    *,
    state: Optional[Any] = None,
    history_loader: Optional[Any] = None,
    _fence_guard: bool = False,
) -> List[Diagnostic]:
    """Refuse a `- Readiness:` value that no review in the plan's history accounts for (rdattest)."""
    raw = _read_state_field(
        state, "readiness", doc, S.META_READINESS, fence_guard=_fence_guard
    )
    if raw is None or not str(raw).strip():
        # Absent is the correct authoring state and is silent, by design.
        return []
    events = _get_history_events(doc, history_loader)
    for ev in events:
        if ev.get("op") == "review" and ev.get("source") != "review-file":
            return []
        line = ev.get("line")
        if isinstance(line, str) and _REVIEW_EVIDENCE_RE.search(line):
            return []
    return [
        Diagnostic(
            0,
            0,
            C_READINESS_UNATTESTED,
            f"{S.META_READINESS}: '{str(raw).strip()}' is a REVIEW OUTPUT but no review verdict "
            "appears in '## Workflow history'. Do not write this field when authoring: the "
            "auto-approve gate reads it BEFORE the history, so a hand-written value asserts that a "
            "review cleared the plan when none has. Remove the line and let /aw-plan-review write it.",
        )
    ]


_READINESS_GATED_STATUSES = frozenset({"reviewed"}) | S.READY_TO_EXECUTE


def check_readiness_required(
    doc: ParsedDoc,
    *,
    state: Optional[Any] = None,
    _fence_guard: bool = False,
) -> List[Diagnostic]:
    """IPD-M113: Refuse a reviewed or approved plan lacking `- Readiness:` (rdyreq 75zux-dap64).

    Keyed on STATUS, not on checkpoint, so the R6 exhaustion path (which leaves
    `to-review`) is excluded structurally and needs no exemption clause, whereas a
    checkpoint-keyed rule would fire on an R6 plan left field-less by contract.
    Gated status set is derived from frozenset({"reviewed"}) | ipd_schema.READY_TO_EXECUTE
    so auto-approved is covered without a second literal.
    """
    raw_status = _read_state_status(state, doc, fence_guard=_fence_guard)
    if raw_status is None:
        return []
    status = str(raw_status).strip().lower()
    if status not in _READINESS_GATED_STATUSES:
        return []
    raw_readiness = _read_state_field(
        state, "readiness", doc, S.META_READINESS, fence_guard=_fence_guard
    )
    if raw_readiness is not None and str(raw_readiness).strip():
        return []
    return [
        Diagnostic(
            0,
            0,
            C_READINESS_REQUIRED,
            f"{S.META_READINESS}: missing or blank on a plan with '- Status: {raw_status}'. "
            "A plan at reviewed or ready-to-execute status must carry a structured readiness "
            "attestation. Do not hand-write this field: re-run /aw-plan-review, which writes it. "
            "If the plan was approved directly without a review, it must be reviewed before it can execute.",
        )
    ]


_COVERAGE_HIST_RE = re.compile(
    r"^-\s+(?:\d{4}-\d{2}-\d{2})\s+coverage\s+(pass|fail)\b.*?fingerprint\s+([0-9a-fA-F]+)",
    re.MULTILINE,
)


def check_coverage_record(
    doc: ParsedDoc,
    text: str,
    *,
    state: Optional[Any] = None,
    history_loader: Optional[Any] = None,
    _fence_guard: bool = False,
) -> List[Diagnostic]:
    """IPD-M112: coverage record must be complete and attested in workflow history."""
    cov = _read_state_field(
        state, "coverage", doc, S.META_COVERAGE, fence_guard=_fence_guard
    )
    fp = _read_state_field(
        state,
        "coverage_fingerprint",
        doc,
        S.META_COVERAGE_FINGERPRINT,
        fence_guard=_fence_guard,
    )
    chk = _read_state_field(
        state,
        "coverage_checked",
        doc,
        S.META_COVERAGE_CHECKED,
        fence_guard=_fence_guard,
    )

    has_cov = cov is not None
    has_fp = fp is not None
    has_chk = chk is not None

    if not (has_cov or has_fp or has_chk):
        return []

    st_id6 = (
        getattr(state, "id6", None)
        if (state is not None and not getattr(state, "id_derived", False))
        else None
    )
    id6 = (
        (str(st_id6 or "").strip())
        or (doc.meta_fields.get("Id") or "").strip()
        or "<id6>"
    )
    remedy_msg = f"Fix it with `aw ipd coverage {id6}`."

    events = _get_history_events(doc, history_loader)
    has_structured_cov_event = any(ev.get("op") == "coverage" for ev in events)
    # Post-cutover `op: "coverage"` events record `coverage` and `coverage_fingerprint`
    # without migration-only `coverage_checked` (the timestamp lives on the event envelope).
    require_checked = not (
        getattr(doc, "log_format", False) or has_structured_cov_event
    )

    if not (has_cov and has_fp and (has_chk or not require_checked)):
        missing = []
        if not has_cov:
            missing.append(S.META_COVERAGE)
        if not has_fp:
            missing.append(S.META_COVERAGE_FINGERPRINT)
        if require_checked and not has_chk:
            missing.append(S.META_COVERAGE_CHECKED)
        return [
            Diagnostic(
                0,
                0,
                C_COVERAGE_RECORD,
                f"coverage record is incomplete: missing {', '.join(missing)}. {remedy_msg}",
            )
        ]

    cov_val = str(cov).strip().lower()
    if cov_val not in ("pass", "fail"):
        return [
            Diagnostic(
                0,
                0,
                C_COVERAGE_RECORD,
                f"coverage record has invalid value '{cov}'; expected 'pass' or 'fail'. {remedy_msg}",
            )
        ]

    if cov_val == "fail":
        has_findings = any(h.title == S.H_COVERAGE_FINDINGS for h in doc.h2)
        if not has_findings:
            return [
                Diagnostic(
                    0,
                    0,
                    C_COVERAGE_RECORD,
                    f"coverage record reports 'fail' but plan lacks a '## Coverage findings' section. {remedy_msg}",
                )
            ]

    fp_clean = str(fp).strip()
    prefix = fp_clean[:12] if len(fp_clean) >= 12 else fp_clean

    matched = False
    for ev in events:
        if ev.get("op") == "coverage":
            ev_cov = str(ev.get("coverage") or "").strip().lower()
            ev_fp = str(ev.get("coverage_fingerprint") or "").strip()
            if (
                ev_cov == cov_val
                and ev_fp
                and (ev_fp.startswith(prefix) or prefix.startswith(ev_fp))
            ):
                matched = True
                break
        line = ev.get("line")
        if isinstance(line, str):
            m = _COVERAGE_HIST_RE.search(line)
            if m:
                hist_verdict = m.group(1).lower()
                hist_fp = m.group(2)
                if hist_verdict == cov_val and (
                    hist_fp.startswith(prefix) or prefix.startswith(hist_fp)
                ):
                    matched = True
                    break

    if not matched:
        return [
            Diagnostic(
                0,
                0,
                C_COVERAGE_RECORD,
                f"coverage record ({cov_val}) has no matching 'coverage' line in '## Workflow history' with fingerprint prefix {prefix}. {remedy_msg}",
            )
        ]

    return []


def exec_evidence_applies(
    doc: ParsedDoc,
    *,
    state: Optional[Any] = None,
    path: Optional[Path] = None,
    _fence_guard: bool = False,
) -> bool:
    """True when IPD-S409 / IPD-S410 pre-transition evidence checks apply to ``doc``.

    Exempts orchestrator plans (whose typed CONFIRM rows are natively child-artifact-bound),
    plans dated strictly before ``EXEC_EVIDENCE_CUTOVER_DATE``, and plans carrying no parseable
    ``YYYY-MM-DD`` date (matching ``FOLLOWABLE_CUTOVER_DATE`` and ``_citation_anchor_applies``).
    """
    state_kind = _read_state_field(
        state, "plan_role", doc, "Kind", fence_guard=_fence_guard
    )
    doc_kind = doc.meta_fields.get("Kind")
    if (
        str(state_kind or "").strip().lower() == S.KIND_ORCHESTRATOR
        or str(doc_kind or "").strip().lower() == S.KIND_ORCHESTRATOR
    ):
        return False
    raw = doc.meta_fields.get("Date") or _resolve_state_date(state, path=path)
    if not raw:
        return False
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", str(raw).strip())
    if m is None:
        return False
    return "{0}{1}{2}".format(*m.groups()) >= EXEC_EVIDENCE_CUTOVER_DATE


def check_checkpoint(
    doc: ParsedDoc,
    checkpoint: str,
    directory: Optional[str],
    *,
    state: Optional[Any] = None,
    history_loader: Optional[Any] = None,
    path: Optional[Path] = None,
    _fence_guard: bool = False,
) -> List[Diagnostic]:
    """Checkpoint-specific state requirements (spec Section 9.2)."""
    diags: List[Diagnostic] = []
    status = _read_state_status(state, doc, fence_guard=_fence_guard) or ""
    if not S.checkpoint_allows_status(checkpoint, status, directory):
        diags.append(
            Diagnostic(
                0,
                0,
                C_CHECKPOINT,
                f"status '{status}' is incompatible with checkpoint '{checkpoint}'",
            )
        )
    if checkpoint == "pre-execution":
        for oq in doc.open_questions:
            if oq.get("Blocking") == "yes" and oq.get("Status") == "open":
                try:
                    oq_line = int(oq.get("line", "0") or 0)
                except (TypeError, ValueError):
                    oq_line = 0
                diags.append(
                    Diagnostic(
                        oq_line,
                        1,
                        C_CHECKPOINT,
                        "{0}: unresolved blocking question at pre-execution".format(
                            _oq_label(oq)
                        ),
                    )
                )
    if checkpoint == "pre-transition":
        enforce_evidence = exec_evidence_applies(
            doc, state=state, path=path, _fence_guard=_fence_guard
        )
        e_bound_by_suffix: Dict[Optional[int], bool] = {}
        for lf in doc.exec_leaves:
            if lf.kind != "E":
                continue
            is_performed = lf.fields.get("Execution state") == "performed"
            if not is_performed:
                diags.append(
                    Diagnostic(
                        lf.line,
                        1,
                        C_CHECKPOINT,
                        f"{lf.ident}: not 'performed' at pre-transition",
                    )
                )
            if enforce_evidence:
                receipt_val = ""
                for fld in S.ACTION_RECEIPT_FIELDS:
                    cand = lf.fields.get(fld, "").strip()
                    if cand:
                        receipt_val = cand
                        break
                err = S.execution_receipt_error(receipt_val)
                if err is not None:
                    diags.append(
                        Diagnostic(
                            lf.line,
                            1,
                            C_EXEC_RECEIPT,
                            f"{lf.ident}: {err}",
                        )
                    )
                e_bound_by_suffix[S.suffix_of(lf.ident)] = err is None and is_performed
        for lf in doc.valid_leaves:
            if lf.kind == "V":
                if lf.fields.get("Result") != "pass":
                    diags.append(
                        Diagnostic(
                            lf.line,
                            1,
                            C_CHECKPOINT,
                            f"{lf.ident}: not 'pass' at pre-transition",
                        )
                    )
                obs_val = lf.fields.get("Observed evidence", "").strip()
                if not obs_val:
                    diags.append(
                        Diagnostic(
                            lf.line,
                            1,
                            C_CHECKPOINT,
                            f"{lf.ident}: empty Observed evidence at pre-transition",
                        )
                    )
                elif enforce_evidence:
                    binding_val = ""
                    for fld in S.EVIDENCE_BINDING_FIELDS:
                        cand = lf.fields.get(fld, "").strip()
                        if cand:
                            binding_val = cand
                            break
                    v_err = S.validation_evidence_error(
                        obs_val,
                        evidence_binding=binding_val,
                        matching_e_bound=e_bound_by_suffix.get(
                            S.suffix_of(lf.ident), True
                        ),
                    )
                    if v_err is not None:
                        diags.append(
                            Diagnostic(
                                lf.line,
                                1,
                                C_VALID_EVIDENCE,
                                f"{lf.ident}: {v_err}",
                            )
                        )
    if checkpoint == "post-transition":
        if status == "executed":
            from agent_workflows import artifact_meta as _meta

            events = _get_history_events(doc, history_loader)
            has_executed = False
            for ev in events:
                if (
                    ev.get("op") == "transition"
                    and str(ev.get("to") or "").strip().lower() == "executed"
                ):
                    has_executed = True
                    break
                line_text = ev.get("line")
                if (
                    isinstance(line_text, str)
                    and _meta.history_record_status_token(line_text) == "executed"
                ):
                    has_executed = True
                    break
            if not has_executed:
                diags.append(
                    Diagnostic(
                        0,
                        0,
                        C_EXEC_HISTORY,
                        "plan with 'Status: executed' must carry an 'executed' ## Workflow history entry at post-transition",
                    )
                )
            # ipdgates Order 63mic-roq75: the NEWEST terminal `executed` entry (the one this transition
            # wrote) MUST carry a non-generic actor AND a nonempty summary. Applied FORWARD-ONLY:
            # grandfather the existing executed tree by keying on Order 02's cutoff marker - a plan
            # WITHOUT a real `Scope-Paths` allowlist (absent, or `Scope-Paths: grandfathered`) is
            # pre-cutoff and is NOT subject to the strict attribution rule (OQ-01).
            diags.extend(_check_terminal_attribution(doc, history_events=events))
    return diags


def _is_grandfathered_for_attribution(doc: ParsedDoc) -> bool:
    """True when the plan is PRE-CUTOFF for the Order-63mic-roq75 attribution lint (grandfathered).

    Consumes Order 74set-jog30's cutoff marker: a plan with NO real `Scope-Paths` allowlist (the field is
    absent, or its value is the reserved `grandfathered` sentinel) predates the machinery and is not
    subject to the strict actor/summary rule. A plan declaring a REAL allowlist is post-cutoff.
    """
    sp = doc.meta_fields.get(S.META_SCOPE_PATHS)
    if not sp:
        return True
    _paths, is_grandfathered, _errs = S.parse_scope_paths(sp)
    return is_grandfathered


def _format_event_actor(ev: Dict[str, Any]) -> str:
    """Format a structured ``artifact_meta`` event actor dict into an attribution string."""
    actor = ev.get("actor")
    if isinstance(actor, str):
        return actor.strip()
    if not isinstance(actor, dict):
        return ""
    tool = str(actor.get("tool") or "").strip()
    model = str(actor.get("model") or "").strip()
    host = str(actor.get("host") or "").strip()
    if model:
        prefix = host or tool
        return f"{prefix}/{model}" if prefix else model
    if ev.get("by_human") and tool == "aw set":
        return "aw set, --by-human"
    return tool


def _newest_executed_history(
    doc: ParsedDoc,
    *,
    history_events: Optional[List[Dict[str, Any]]] = None,
):
    """Return the parsed (actor, msg) of the NEWEST `executed` history entry, or None.

    Legacy history entries are stored newest-first, while structured ``artifact_meta`` event logs
    are chronological (``seq`` ascending), so structured ``transition`` events are checked from
    newest to oldest when present, and legacy ``line`` entries are scanned top-down.
    """
    from agent_workflows import artifact_meta as _meta

    if history_events is not None:
        # Check structured transition events newest-first (ascending seq in event logs).
        for ev in reversed(history_events):
            if (
                ev.get("op") == "transition"
                and str(ev.get("to") or "").strip().lower() == "executed"
            ):
                return _format_event_actor(ev), str(ev.get("message") or "").strip()
        # Fall back to legacy history lines in file order (newest-first).
        for ev in history_events:
            line_text = ev.get("line")
            if not isinstance(line_text, str):
                continue
            m = _HISTORY_ATTRIB_RE.match(line_text.strip())
            if m and m.group("status").rstrip(":").lower() == "executed":
                return m.group("actor").strip(), m.group("msg").strip()
            if _meta.history_record_status_token(line_text) == "executed":
                return "", ""
        return None
    for _lineno, line_text in doc.history_lines:
        m = _HISTORY_ATTRIB_RE.match(line_text.strip())
        if m and m.group("status").rstrip(":").lower() == "executed":
            return m.group("actor").strip(), m.group("msg").strip()
        # A bare `executed` line without the (actor): msg shape also counts as the newest executed
        # entry but with an empty actor/msg (so the attribution rule flags it).
        if _meta.history_record_status_token(line_text) == "executed":
            return "", ""
    return None


def _check_terminal_attribution(
    doc: ParsedDoc,
    *,
    history_events: Optional[List[Dict[str, Any]]] = None,
) -> List[Diagnostic]:
    """Reject a generic/empty actor or empty summary on the newest `executed` entry (Order 63mic-roq75)."""
    if _is_grandfathered_for_attribution(doc):
        return []  # pre-cutoff: do not retroactively fail the grandfathered executed tree
    newest = _newest_executed_history(doc, history_events=history_events)
    if newest is None:
        return []  # the missing-executed-entry case is already covered by C_EXEC_HISTORY
    actor, msg = newest
    out: List[Diagnostic] = []
    if not actor or actor in _GENERIC_ACTORS:
        out.append(
            Diagnostic(
                0,
                0,
                C_EXEC_ATTRIBUTION,
                "the newest 'executed' history entry must name a non-generic actor/model "
                "(the machine-default 'aw set' / an empty actor is rejected); run the transition "
                "via `aw ipd finalize --actor <agent/model>`",
            )
        )
    if not msg:
        out.append(
            Diagnostic(
                0,
                0,
                C_EXEC_ATTRIBUTION,
                "the newest 'executed' history entry must carry a nonempty summary",
            )
        )
    return out


def _scope_paths_gate_applies(checkpoint: str, status: str) -> bool:
    """True when the conditional Scope-Paths requirement is in force (Order 74set-jog30).

    It fires at the `pre-execution` checkpoint AND for any plan whose persisted `Status` is at the
    ready-to-execute tier (`approved`/`auto-approved`), so an approved plan cannot slip past the
    gate regardless of the requested checkpoint. It does NOT fire at `author`/`review-finalize`
    (drafting/review) so a fresh draft and every un-stamped pending plan still lint clean until
    they reach the gate.
    """
    return checkpoint == "pre-execution" or status in S.READY_TO_EXECUTE


def _read_formatted_state_meta(
    state: Optional[Any],
    st_key: str,
    doc: ParsedDoc,
    meta_key: str,
    *,
    fence_guard: bool = False,
) -> Optional[str]:
    """Read and format a logical metadata field from ``State`` with ``doc.meta_fields`` fallback."""
    if state is not None:
        if fence_guard and meta_key not in doc.meta_fields:
            return None
        st_fields = getattr(state, "fields", None)
        if isinstance(st_fields, dict):
            formatted = _format_state_meta_value(
                st_key, st_fields.get(st_key), st_fields
            )
            if formatted is not None:
                return formatted
    return doc.meta_fields.get(meta_key)


_SCOPE_PLACEHOLDER_STATUSES = frozenset(
    ("to-review", "reviewed", "approved", "auto-approved")
)
_SCOPE_PLACEHOLDER_CHECKPOINTS = frozenset(
    ("review-finalize", "review-readiness", "pre-execution")
)


def check_scope_paths(
    doc: ParsedDoc,
    checkpoint: str,
    directory: Optional[str],
    *,
    state: Optional[Any] = None,
    _fence_guard: bool = False,
) -> Tuple[List[Diagnostic], List[Diagnostic]]:
    """Conditional Scope-Paths enforcement (Order 74set-jog30). Returns (blocking, advisory).

    At the ready-to-execute gate (Section 9.2): a plan with NO `Scope-Paths` field is a BLOCKING
    error; a plan carrying `Scope-Paths: grandfathered` yields only an ADVISORY diagnostic
    (non-blocking); a plan declaring a REAL allowlist is validated against the Section 4.5 grammar
    (malformed = BLOCKING). Terminal-dir records never reach this function (they short-circuit to
    the `legacy` disposition in `lint_text`), so grandfathered terminal plans are unaffected.

    An explicit scaffold ``TODO`` placeholder in ``scope_paths`` is ALSO blocking once a plan
    leaves ``draft`` (``to-review``, ``reviewed``, ``approved``, ``auto-approved``) or is linted
    at ``review-finalize`` / ``review-readiness`` / ``pre-execution``, so a freshly scaffolded
    plan cannot pass review and human approval only to fail at execution launch.
    """
    blocking: List[Diagnostic] = []
    advisory: List[Diagnostic] = []
    status = _read_state_status(state, doc, fence_guard=_fence_guard) or ""
    value = _read_formatted_state_meta(
        state, "scope_paths", doc, S.META_SCOPE_PATHS, fence_guard=_fence_guard
    )
    if not _scope_paths_gate_applies(checkpoint, status):
        if (
            value is not None
            and (
                checkpoint in _SCOPE_PLACEHOLDER_CHECKPOINTS
                or status in _SCOPE_PLACEHOLDER_STATUSES
            )
            and S.is_todo_scope_placeholder(value)
        ):
            blocking.append(
                Diagnostic(
                    0,
                    0,
                    C_SCOPE_PATHS,
                    "Scope-Paths: Scope-Paths is still the scaffold placeholder; declare the "
                    "repo-relative paths this plan may change (use `aw ipd scope set <id> <paths...>` "
                    "or `aw ipd set <status> <id> --scope-paths <paths>`)",
                )
            )
        return blocking, advisory
    if value is None:
        blocking.append(
            Diagnostic(
                0,
                0,
                C_SCOPE_PATHS,
                "Scope-Paths is required at the ready-to-execute gate: declare a comma-separated "
                "allowlist of repo-relative paths/pathspecs (via `aw ipd scope set <id> <paths...>`), "
                "or the sentinel 'grandfathered'",
            )
        )
        return blocking, advisory
    _paths, is_grandfathered, errors = S.parse_scope_paths(value)
    if is_grandfathered:
        advisory.append(
            Diagnostic(
                0,
                0,
                C_SCOPE_PATHS,
                "Scope-Paths: grandfathered is advisory-satisfied (pre-cutoff plan); a re-reviewed "
                "or new plan should declare a real path allowlist",
            )
        )
        return blocking, advisory
    for err in errors:
        blocking.append(Diagnostic(0, 0, C_SCOPE_PATHS, "Scope-Paths: {0}".format(err)))
    return blocking, advisory


def check_plan_priority(
    doc: ParsedDoc,
    checkpoint: str,
    directory: Optional[str],
    *,
    state: Optional[Any] = None,
    _fence_guard: bool = False,
) -> Tuple[List[Diagnostic], List[Diagnostic]]:
    """Conditional Priority enforcement at ready-to-execute gate (planprio 17mox-xoc89 E-03).

    Returns (blocking, advisory). At the ready-to-execute gate (Section 9.2):
    - missing Priority is a BLOCKING error (IPD-M110);
    - Priority: grandfathered yields an ADVISORY diagnostic (non-blocking);
    - Priority: unresolved is a BLOCKING error (scaffold placeholder);
    - valid vocabulary value is silent (pass).
    """
    blocking: List[Diagnostic] = []
    advisory: List[Diagnostic] = []
    status = _read_state_status(state, doc, fence_guard=_fence_guard) or ""
    if not _scope_paths_gate_applies(checkpoint, status):
        return blocking, advisory
    value = _read_formatted_state_meta(
        state, "priority", doc, S.META_PRIORITY, fence_guard=_fence_guard
    )
    if value is None:
        blocking.append(
            Diagnostic(
                0,
                0,
                C_PRIORITY,
                "Priority is required at the ready-to-execute gate: declare a priority "
                "(low|medium|high), or the sentinel 'grandfathered'",
            )
        )
        return blocking, advisory
    _prio, is_grandfathered, err = S.parse_plan_priority(value)
    if is_grandfathered:
        advisory.append(
            Diagnostic(
                0,
                0,
                C_PRIORITY,
                "Priority: grandfathered is advisory-satisfied (pre-cutoff plan); a re-reviewed "
                "or new plan should declare a real priority",
            )
        )
        return blocking, advisory
    if err:
        blocking.append(Diagnostic(0, 0, C_PRIORITY, f"Priority: {err}"))
    return blocking, advisory


def check_plan_work_kind(
    doc: ParsedDoc,
    checkpoint: str,
    directory: Optional[str],
    *,
    state: Optional[Any] = None,
    _fence_guard: bool = False,
) -> Tuple[List[Diagnostic], List[Diagnostic]]:
    """Conditional Work-Kind enforcement at ready-to-execute gate (planprio 17mox-xoc89 E-03).

    Returns (blocking, advisory). At the ready-to-execute gate (Section 9.2):
    - missing Work-Kind is a BLOCKING error (IPD-M111);
    - Work-Kind: grandfathered yields an ADVISORY diagnostic (non-blocking);
    - Work-Kind: unresolved is a BLOCKING error (scaffold placeholder);
    - valid vocabulary value is silent (pass).
    """
    blocking: List[Diagnostic] = []
    advisory: List[Diagnostic] = []
    status = _read_state_status(state, doc, fence_guard=_fence_guard) or ""
    if not _scope_paths_gate_applies(checkpoint, status):
        return blocking, advisory
    value = _read_formatted_state_meta(
        state, "work_kind", doc, S.META_WORK_KIND, fence_guard=_fence_guard
    )
    if value is None:
        blocking.append(
            Diagnostic(
                0,
                0,
                C_WORK_KIND,
                "Work-Kind is required at the ready-to-execute gate: declare a work kind "
                "(bug|feature|chore|security|followup), or the sentinel 'grandfathered'",
            )
        )
        return blocking, advisory
    _wk, is_grandfathered, err = S.parse_plan_work_kind(value)
    if is_grandfathered:
        advisory.append(
            Diagnostic(
                0,
                0,
                C_WORK_KIND,
                "Work-Kind: grandfathered is advisory-satisfied (pre-cutoff plan); a re-reviewed "
                "or new plan should declare a real work kind",
            )
        )
        return blocking, advisory
    if err:
        blocking.append(Diagnostic(0, 0, C_WORK_KIND, f"Work-Kind: {err}"))
    return blocking, advisory


# ipddeps Order 75zec-yag10 (spec 76hik-sih74 2.9-2.11): phased cross-IPD Item-Dependencies enforcement.
# lint_text is PURE, so it only performs the SYNTAX-level checks (missing / unresolved / malformed)
# here; the RESOLUTION-level checks (dangling / ambiguous / cycle) need the repo and are added in
# lint_file via the ONE shared check_engine evaluator. The rule IDs are the shared
# `check.ipd-dependency-*` family so every surface reports the same rule.
_DEP_BLOCKING_CHECKPOINTS = frozenset(
    ("review-finalize", "pre-execution", "pre-transition")
)
_DEP_FEDERATED_CHECKPOINTS = frozenset(
    ("author", "review-finalize", "pre-execution", "pre-transition")
)


def check_item_dependencies(
    doc: ParsedDoc,
    checkpoint: str,
    directory: Optional[str],
    *,
    state: Optional[Any] = None,
    _fence_guard: bool = False,
) -> Tuple[List[Diagnostic], List[Diagnostic]]:
    """Pure SYNTAX-level Item-Dependencies enforcement. Returns (blocking, advisory).

    At `author`: a valid statement passes; a missing statement or the `unresolved` sentinel is
    ADVISORY (an honest not-ready draft); a malformed statement is always BLOCKING. At
    review-finalize/pre-execution/pre-transition: missing / `unresolved` / malformed are BLOCKING.
    Resolution (dangling/ambiguous/cycle) is added by lint_file (needs the repo).
    """
    blocking: List[Diagnostic] = []
    advisory: List[Diagnostic] = []
    is_blocking_phase = checkpoint in _DEP_BLOCKING_CHECKPOINTS
    raw = _read_formatted_state_meta(
        state,
        "item_dependencies",
        doc,
        S.META_ITEM_DEPENDENCIES,
        fence_guard=_fence_guard,
    )
    if raw is None:
        # MISSING-statement mandatoriness is CUTOVER-conditional (spec 2.11) and lint_text is PURE
        # (no repo -> cannot know the cutover). Emitting a finding here would either mass-fail /
        # pollute the advisory channel for the entire pre-cutover corpus. So the pure lint emits
        # NOTHING for a missing statement; the repo-aware, cutover-gated MISSING enforcement (which
        # blocks only a POST-CUTOVER plan at a blocking phase) is applied in lint_file via the shared
        # evaluator. Pre-cutover / no-cutover plans are thus grandfathered and never mass-failed.
        return blocking, advisory
    value = raw.strip()
    if value == S.ITEM_DEPENDENCIES_UNRESOLVED:
        plan_status = str(getattr(state, "status", "") or "").strip().lower()
        blocks_unresolved = is_blocking_phase or plan_status in (
            "to-review",
            "reviewed",
            "approved",
            "auto-approved",
        )
        diag = Diagnostic(
            0,
            0,
            S.RULE_IPD_DEP_UNRESOLVED,
            "Item-Dependencies is still the `unresolved` scaffold sentinel; resolve it with "
            "`aw ipd dependencies set <id6> none|<edge...>` before review-readiness/execution",
        )
        (blocking if blocks_unresolved else advisory).append(diag)
        return blocking, advisory
    _edges, _ready, err = S.parse_item_dependencies(value)
    if err:
        # malformed is always blocking (an invalid statement is never acceptable)
        blocking.append(
            Diagnostic(0, 0, S.RULE_IPD_DEP_MALFORMED, f"Item-Dependencies: {err}")
        )
    return blocking, advisory


# --------------------------------------------------------------------------------------
# The typed child-tracking row (spec `94van-duw76` R1a/R3/R7/R8), orchtyped `42fap-nob10`
# --------------------------------------------------------------------------------------
#
# THIS IS THE ONE IMPLEMENTATION OF THE RULE (R3). `/plan-review` (child `11cak-roh25`) and both runners
# (child `79gac-huz48`) call :func:`orchestrator_row_conformance`; neither may carry a second regex or a
# "cheap version", which is the drift R3 exists to prevent.
#
# WHY IT LIVES HERE rather than in a new shared module (this plan's OQ-01, resolved from repository
# evidence). `runner_shared` keeps EXACTLY `{render_stream, runner_profiles}` as its module-level
# first-party imports by convention. The former pin `tests/test_orchestrator_probe_cache.py::
# test_no_new_module_level_first_party_import_in_runner_shared` was a code pin retired under
# `GUIDING_PRINCIPLES` P16 in `80db6750c` and will not return; the convention is held by review
# rather than by a test, so adding a new module import in `runner_shared` would violate that reviewed
# convention. `runner_shared` already reaches `ipd_lint` through function-local imports in four places,
# which is how a runner reaches this.
#
# EVERY FIRST-PARTY IMPORT THIS SECTION NEEDS IS FUNCTION-LOCAL, AND THAT IS REQUIRED RATHER THAN
# STYLISTIC: `ipd_set_plan` imports `ipd_lint` AT MODULE LEVEL, so a module-level import of it here
# would close an import cycle. The established precedent in this file is `_name_conformant`, which
# imports `artifact_naming` in its body.

#: The machine reasons a row can be refused for. A consumer routes on these; humans read `message`.
ORCH_ROW_NOT_TYPED = "not-a-typed-child-tracking-row"
ORCH_ROW_CHILD_UNKNOWN = "child-id6-is-not-a-row-of-this-orchestrators-child-table"
ORCH_ROW_STATUS_UNKNOWN = "status-is-outside-the-plan-status-vocabulary"
ORCH_ROW_NO_DEPENDS = "missing-the-depends-on-edge"
ORCH_ROW_TABLE_UNUSABLE = "child-table-cannot-resolve-a-child-id6"

#: The THREE CONTENT REQUIREMENTS of R7, held as data so the message cannot drift from the rule and
#: so a test can assert the CONTENTS rather than an exact string (which would make every wording
#: improvement a test failure). Spec `94van-duw76` R7: the refusal states what is wrong and why, forbids
#: satisfying it by deletion, and names BOTH remedies WITHOUT PRESCRIBING either.
ORCH_ROW_INVARIANT = (
    "an Order-0 orchestrator is retired PROGRAMMATICALLY, with the pre-transition E-*/V-* checkpoint "
    "deliberately skipped, so a step parked on a parent is performed by NOBODY and is marked complete "
    "having never run"
)
ORCH_ROW_NO_DELETION = (
    "DELETING the item is NOT an acceptable fix: the checklist is what makes a Set execute completely "
    "and in order when it is run BY HAND, so deleting it causes the lost work this rule prevents"
)
ORCH_ROW_REMEDIES = (
    "two remedies are legitimate and this rule does not prescribe either: MOVE the step into a child "
    "plan whose `- Item-Dependencies:` put it in the right order, OR REMOVE it because a child "
    "already covers it (which is removal for redundancy, not deletion to silence this rule)"
)
#: The canonical form, derived from the single grammar datum that compiles _ORCH_ROW_RE,
#: so the instruction an author reads, the regex that refuses them, and the scaffold
#: skeleton have ONE source (spec OQ-01's proposed direction applied to code; the prose copy
#: in spec 94van-duw76 R1a, plus the absent documentation surface, survive outside this plan's reach).
ORCH_ROW_CANONICAL = orch_row_canonical()


def render_orchestrator_row(
    ident: Optional[str] = None,
    child_id6: Optional[str] = None,
    status: Optional[str] = None,
    ticked: bool = False,
    *,
    tokens: Sequence[OrchestratorRowToken] = ORCH_ROW_GRAMMAR,
) -> str:
    """Render a conforming orchestrator child-tracking row from typed field values.

    Substitutes into the grammar token sequence rather than formatting a second template
    string, so the grammar has a single statement in the tree.
    """
    pfx_token = tokens[0][0]
    prefix = pfx_token.replace("[ ]", "[x]") if ticked else pfx_token
    ident_str = tokens[1][0] if ident is None else ident
    child_str = tokens[3][0] if child_id6 is None else child_id6
    status_str = tokens[5][0] if status is None else status
    return "".join(
        (
            prefix,
            ident_str,
            tokens[2][0],
            child_str,
            tokens[4][0],
            status_str,
        )
    )


class OrchestratorRow(NamedTuple):
    """One orchestrator checklist row, with its three typed fields or its refusal.

    PER-ROW DETAIL RATHER THAN A BARE BOOL is required by R8 (a consumer reports EVERY finding, not
    the first) and by R3: children `11cak-roh25` and `79gac-huz48` render their own output from these fields, so
    a bool would force each to re-derive the rule.
    """

    line: int  # 1-based line of the row
    ident: str  # "E-NN" when the row parses as an E item, else ""
    row: str  # the row as written (reconstructed canonical single line)
    child_id6: str  # typed field 1, "" when the row did not parse
    status: str  # typed field 2, "" when the row did not parse
    depends_on: str  # typed field 3 (the `Depends on:` edge), "" when absent
    conforming: bool
    reason: str  # one of the ORCH_ROW_* reasons, "" when conforming
    message: str  # the rendered R7 refusal, "" when conforming


class OrchestratorRowResult(NamedTuple):
    """The verdict for a whole orchestrator: every row, plus any table-level cause."""

    applies: bool  # False for a `Kind: child` plan (the rule is orchestrator-only)
    conforming: bool
    rows: Tuple[OrchestratorRow, ...]
    table_reason: str  # why the child table could not resolve an id6 ("" when it could)
    declared_orders: Tuple[str, ...]  # the Order tokens `parse_child_table` resolved

    @property
    def findings(self) -> Tuple[OrchestratorRow, ...]:
        return tuple(r for r in self.rows if not r.conforming)


def render_orchestrator_row_refusal(
    *, row: str, ident: str, reason: str, detail: str
) -> str:
    """Render the R7 refusal for one row. The ONLY place this message is composed."""
    where = "{0} ".format(ident) if ident else ""
    return (
        "{where}is not a typed child-tracking row ({reason}): {detail}. "
        "Write it as `{canonical}`. WHY: {invariant}. {no_deletion}. FIX: {remedies}. "
        "Row as written: {row!r}"
    ).format(
        where=where,
        reason=reason,
        detail=detail,
        canonical=ORCH_ROW_CANONICAL,
        invariant=ORCH_ROW_INVARIANT,
        no_deletion=ORCH_ROW_NO_DELETION,
        remedies=ORCH_ROW_REMEDIES,
        row=row,
    )


def _child_id6_index(text: str) -> Tuple[FrozenSet[str], str]:
    """The id6s an orchestrator's own child table declares, and why it could not be read.

    THE ID CELLS COME FROM ``runner_shared.child_table_rows``, which is ALREADY the shared row-walk
    behind the probe cache and ``parse_declared_child_orders``; consuming it is what R3 requires
    rather than a second table scanner. ``ipd_set_plan.parse_child_table`` deliberately supplies NO
    id6 (its result fields are exactly ``('rows','reason')`` and ``order_to_id`` is an INPUT), so it
    is consumed by the caller for the ORDER GRAPH and its refusal ``reason`` only.

    SIX OF TWELVE LIVE ORCHESTRATORS DECLARE NO ``Id`` COLUMN AT ALL (measured 2026-09-22:
    ``25fuk-xir76``, ``23rec-dem11``, ``78cor-rem47``, ``64nen-kop13``, ``16giv-jav88``, ``52yut-pap24`` use
    ``| Order | File | ... |``). Such a table cannot resolve a child id6, which is an explicit
    REFUSAL naming the missing column, never a silent pass and never a crash.

    ONLY TWO CELL SHAPES RESOLVE, AND THE NARROWNESS IS A MEASURED CORRECTION rather than caution.
    A cell resolves when a BACKTICKED token is a valid id6, or when the WHOLE cell is one; both shapes
    are live (measured 2026-09-22: ``40von-vez38`` writes bare ``47sav-zer94`` while every other table writes
    ``` `42fap-nob10` ``` , sometimes followed by prose as in
    ``` `13qud-bej32` (authored as Order 02 before the placement row existed; runs THIRD) ```).
    SCANNING THE CELL FOR ANY ``\\b[0-9a-z]{6}\\b`` WAS TRIED FIRST AND IS WRONG: an id6 is
    indistinguishable from an ordinary six-letter English word, and the live prose cell
    ``UNAUTHORED, must be written before this Set runs`` resolves to ``before`` under that rule. That
    is not a cosmetic miss, it is a FORGED reference: the cell exists precisely to say the child is
    unauthored, so accepting it would let a typed row claim to track a child nobody has written.
    Validation of this function caught it, which is why the narrow rule is stated here with the reason.
    """
    from agent_workflows import artifact_core as _core
    from agent_workflows import project_schema as _ps
    from agent_workflows import runner_shared as _rs

    rows = _rs.child_table_rows(text)
    if not rows:
        return frozenset(), "no readable `## {0}` table".format(S.H_CHILD_IPDS)
    header_idx = None
    id_idx = None
    for i, cells in enumerate(rows):
        lowered = [c.strip().strip("`").strip().lower() for c in cells]
        if "order" in lowered:
            header_idx = i
            if "id" in lowered:
                id_idx = lowered.index("id")
            break
    if header_idx is None:
        return frozenset(), "child table has no recognizable `Order` header row"
    if id_idx is None:
        return frozenset(), (
            "child table declares no `Id` column (header: {0!r}), so no row can name a child id6; "
            "add the column before a typed row can resolve".format(
                " | ".join(c.strip() for c in rows[header_idx])
            )
        )
    found = set()
    for cells in rows[header_idx + 1 :]:
        if id_idx >= len(cells):
            continue
        cell = cells[id_idx]
        candidates = [t.strip() for t in _BACKTICK_TOKEN_RE.findall(cell)]
        candidates.append(cell.strip())
        for cand in candidates:
            if "/" in cand:
                proj, sep, cid = cand.partition("/")
                if (
                    sep == "/"
                    and "/" not in cid
                    and _ps.validate_federation_name(proj)
                    and _core.is_valid_artifact_id(cid)
                ):
                    found.add(f"{proj}/{cid}")
                    break
            elif _core.is_valid_artifact_id(cand):
                found.add(cand)
                break
    if not found:
        return frozenset(), (
            "child table has an `Id` column but no cell in it resolves to an id6"
        )
    return frozenset(found), ""


def orchestrator_row_conformance(
    text: str, *, doc: Optional[ParsedDoc] = None
) -> OrchestratorRowResult:
    """THE conformance rule for an orchestrator's typed child-tracking rows (R1a, R3).

    Returns a per-ROW verdict plus an overall one. A `Kind: child` plan yields ``applies=False`` and
    is reported conforming, because the rule is about an Order-0 parent's checklist and nothing else.

    KIND IS READ FROM ``doc.meta_fields``, which ``parse`` bounds to the metadata region, so a plan
    QUOTING `- Kind: orchestrator` in its prose is not misclassified.

    ROWS COME FROM ``doc.exec_leaves``, which ``parse`` builds from ``_structural_lines``, so a
    conforming-shaped row quoted inside a fenced code block is not seen at all. That is deliberate:
    this plan's own body quotes the grammar template, and a raw-line scan would flag a plan for
    describing the rule.

    AN UNUSABLE CHILD TABLE MEANS CONFORMANCE IS UNKNOWN, NOT SATISFIED, so every row is refused with
    the cause surfaced rather than passing by default.
    """
    if doc is None:
        doc = parse(text)
    if doc.meta_fields.get("Kind") != S.KIND_ORCHESTRATOR:
        return OrchestratorRowResult(False, True, (), "", ())

    from agent_workflows import ipd_set_plan as _isp

    table = _isp.parse_child_table(text)
    declared_orders = tuple(sorted((table.rows or {}).keys(), key=lambda s: int(s)))
    id6s, id_reason = _child_id6_index(text)
    # PRECEDENCE, stated because two live orchestrators hit both causes at once (`25fuk-xir76`): BOTH are
    # reported when both apply, because each names a different edit an author must make.
    causes = [c for c in (id_reason, table.reason or "") if c]
    table_reason = "; ".join(causes)

    out: List[OrchestratorRow] = []
    for leaf in doc.exec_leaves:
        raw = "- [{0}] {1}".format("x" if leaf.checked else " ", leaf.text).rstrip()
        m = _ORCH_ROW_RE.match(raw)
        ident = leaf.ident or (m.group(1) if m else "")
        depends_on = (leaf.fields.get("Depends on") or "").strip()
        if m is None:
            out.append(
                OrchestratorRow(
                    leaf.line,
                    ident,
                    raw,
                    "",
                    "",
                    depends_on,
                    False,
                    ORCH_ROW_NOT_TYPED,
                    render_orchestrator_row_refusal(
                        row=raw,
                        ident=ident,
                        reason=ORCH_ROW_NOT_TYPED,
                        detail=(
                            "the row does not match the typed grammar exactly (it must carry no "
                            "prose before or after the three fields; free prose belongs on the "
                            "continuation lines)"
                        ),
                    ),
                )
            )
            continue
        child_id6, status = m.group(2), m.group(3)
        reason = ""
        detail = ""
        if table_reason:
            reason = ORCH_ROW_TABLE_UNUSABLE
            detail = (
                "the row names child {0!r} but this orchestrator's own child table cannot resolve a "
                "child id6, so conformance is UNKNOWN rather than satisfied: {1}".format(
                    child_id6, table_reason
                )
            )
        elif child_id6 not in id6s:
            reason = ORCH_ROW_CHILD_UNKNOWN
            detail = "{0!r} is not a row of this orchestrator's own child table (it declares {1})".format(
                child_id6, ", ".join(sorted(id6s)) or "no id6 at all"
            )
        elif status not in S.RECOGNIZED_STATUS:
            reason = ORCH_ROW_STATUS_UNKNOWN
            detail = "{0!r} is not a plan status; the vocabulary is {1}".format(
                status, ", ".join(sorted(S.RECOGNIZED_STATUS))
            )
        elif not depends_on:
            reason = ORCH_ROW_NO_DEPENDS
            detail = (
                "the row supplies no `- Depends on:` edge, which is the third typed field "
                "(write `- Depends on: none` when it has no predecessor)"
            )
        out.append(
            OrchestratorRow(
                leaf.line,
                ident,
                raw,
                child_id6,
                status,
                depends_on,
                not reason,
                reason,
                ""
                if not reason
                else render_orchestrator_row_refusal(
                    row=raw, ident=ident, reason=reason, detail=detail
                ),
            )
        )
    rows = tuple(out)
    return OrchestratorRowResult(
        True,
        all(r.conforming for r in rows),
        rows,
        table_reason,
        declared_orders,
    )


# THE PHASES AT WHICH THE ROW RULE BLOCKS A LINT. Every inclusion and every exclusion below is a
# MEASUREMENT, not a preference, because this constant is where the rule's blast radius is decided
# and a wrong value here either mass-refuses other agents' approved plans or ships a rule that never
# fires.
#
# `review-finalize` IS THE PRIMARY GATE, because it is where R5's bounded repair loop lives. A
# violation found at review costs a revision; found anywhere later it costs a dead end.
#
# `pre-transition` IS INCLUDED because that is the gate `aw ipd finalize` runs, so a HAND-RUN
# orchestrator cannot reach `executed` carrying an untyped row. Note the runner-owned ROLLUP does not
# pass through it (`ipd_lifecycle.ROLLUP_OMITTED_GATES["pre-transition-ev-checkpoint"]`), so this does
# not block a legitimate retirement.
#
# `author` IS EXCLUDED ON A CORPUS AND SCOPE MEASUREMENT. `aw check plans` sweeps at `author`
# (`check_engine._IPD_LINT_SWEEP_CHECKPOINT`), and that sweep is pending-lane only
# (`check_engine.check_ipd_lint_reach` skips non-pending paths), so the terminal corpus is outside its
# reach by construction. Widening `author` is a separate decision that requires its own measurement of
# the sweep's blast radius across live drafting workflows; spec `76hik-sih74` 2.5b records that mass
# false-refusal at authoring "would teach agents to DELETE the child checklist", the exact failure
# R2/R7 prevent.
#
# `post-transition` IS EXCLUDED MECHANICALLY: it runs on the ALREADY-COMMITTED plan, so a finding there
# cannot refuse anything and would only leave a completed transition `committed-incomplete`.
#
# `pre-execution` IS INCLUDED (plan 21naj-qug99): it is the ready-to-execute gate for `aw ipd begin`, and it
# also arms the runners' pre-queue pre-flight for `approved`/`auto-approved` plans. It was originally
# excluded because the scaffold itself emitted untyped rows; now that `ipd_authoring.build_skeleton`
# emits a conforming skeleton with a typed row and child table, `pre-execution` blocks untyped
# orchestrators at `begin` and queue build without refusing a freshly scaffolded plan.
_ORCH_ROW_BLOCKING_CHECKPOINTS = frozenset(
    ("review-finalize", "pre-execution", "pre-transition")
)


def check_orchestrator_rows(
    doc: ParsedDoc, text: str, checkpoint: str
) -> List[Diagnostic]:
    """`IPD-S407`: every orchestrator checklist row must be a typed child-tracking row.

    Gated on `Kind: orchestrator` (a child plan is untouched) and on the checkpoint (see
    `_ORCH_ROW_BLOCKING_CHECKPOINTS`). Delegates ENTIRELY to
    :func:`orchestrator_row_conformance`; no rule logic lives here, so the linter and both of the
    Set's other consumers cannot disagree.
    """
    if checkpoint not in _ORCH_ROW_BLOCKING_CHECKPOINTS:
        return []
    if doc.meta_fields.get("Kind") != S.KIND_ORCHESTRATOR:
        return []
    result = orchestrator_row_conformance(text, doc=doc)
    # EVERY finding, not the first (R8).
    return [Diagnostic(row.line, 1, C_ORCH_ROW, row.message) for row in result.findings]


# --------------------------------------------------------------------------------------
# Top-level lint
# --------------------------------------------------------------------------------------


class LintResult(NamedTuple):
    disposition: str  # conforming | quarantined | legacy/not evaluated | error
    diagnostics: List[Diagnostic]
    advisories: List[Diagnostic] = []

    @property
    def passing(self) -> bool:
        return self.disposition in S.PASSING_DISPOSITIONS


#: IPD-M105 TERMINAL-TREE DATE CUTOVER (plan 76cap-nuy42 E-02).
#:
#: Evaluates path/status compatibility for plans sitting in terminal directories
#: (executed/superseded/not-executed).
#:
#: CORRECTED MEASUREMENT (plan 76cap-nuy42 F-5, F-6):
#: Evaluating raw `doc.meta_fields['Status']` across the terminal tree yields 25 errors on
#: legacy plans dated 2026-06-30..2026-07-11 carrying prose or upper-case status lines
#: (e.g. `EXECUTED`). Those plans cannot be modified because AGENTS.md and the
#: `ipd-executed-transition-gate` hook forbid adding commits to plans in executed/.
#: Evaluating normalized status via `artifact_meta.read_text` (as `plans.scan` does) yields 0 errors across all 727+
#: terminal plans.
#:
#: SET STRICTLY AFTER 2026-07-11, the newest affected plan date, mirroring the
#: `CITATION_ANCHOR_CUTOVER_DATE` convention. Plans with no parseable `- Date:` or dated
#: before this cutover are treated as pre-cutover and suppressed (returning DISPOSITION_LEGACY).
M105_TERMINAL_CUTOVER_DATE = "20260712"  # compact YYYYMMDD


def _m105_terminal_date_applies(raw_date: Optional[str]) -> bool:
    """True when ``raw_date`` is POST-cutover for terminal path/status checking.

    A plan with NO parseable `- Date:` is treated as PRE-cutover (suppressed). That direction is
    copied from `CITATION_ANCHOR_CUTOVER_DATE` and for its stated reason: `IPD-M101` already owns the
    missing-`Date` complaint, so this rule must not invent a second consequence for the same defect.
    """
    if not raw_date:
        return False
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", str(raw_date).strip())
    if m is None:
        return False
    return "{0}{1}{2}".format(*m.groups()) >= M105_TERMINAL_CUTOVER_DATE


def _m105_terminal_applies(
    doc: ParsedDoc,
    *,
    state: Optional[Any] = None,
    path: Optional[Path] = None,
) -> bool:
    """True when this plan is POST-cutover and subject to terminal path/status checking."""
    raw = _resolve_state_date(state, path=path) if state is not None else None
    if not raw:
        raw = doc.meta_fields.get("Date")
    return _m105_terminal_date_applies(str(raw) if raw is not None else None)


def _is_terminal_dir(directory: Optional[str]) -> bool:
    return directory in ("executed", "superseded", "not-executed")


@functools.lru_cache(maxsize=512)
def _cached_read_ipd_text(text: str) -> Any:
    """Bounded memo for pure ``artifact_meta.read_text(text, record_type='ipd')``.

    Callers treat the returned ``State`` as read-only; keeping this behind
    ``lint_text``'s ``if state is None:`` branch preserves ``state_from_read_text = True``
    and ``_fence_guard`` semantics without changing ``lint_text``'s signature.
    """
    from agent_workflows import artifact_meta as _meta

    return _meta.read_text(text, record_type="ipd")


def lint_text(
    text: str,
    *,
    checkpoint: str = "author",
    directory: Optional[str] = None,
    legacy: bool = False,
    doc: Optional[ParsedDoc] = None,
    citation_anchors: bool = False,
    path: Optional[Path] = None,
    state: Optional[Any] = None,
    _history_loader: Optional[Any] = None,
    excluded_paths: Sequence[str] = (),
    enforce_v2: bool = False,
) -> LintResult:
    """Lint IPD source text. Pure: no I/O. Returns a LintResult (disposition + diagnostics).

    ``doc`` lets a caller that has ALREADY parsed ``text`` hand the parse in, so the document is
    parsed exactly ONCE per lint. ``lint_file`` uses it to share one parse between the pure checks
    here and its own repo-aware checks (12qof-dog93 E-02 requires consuming the already-parsed
    ``doc.open_questions`` rather than re-parsing the plan). ``state`` carries an
    ``artifact_meta.State`` from ``artifact_meta.read``, ``artifact_meta.read_at``, or
    ``artifact_meta.read_text``; when omitted, ``artifact_meta.read_text(text, record_type="ipd")``
    supplies it so string callers stay unchanged. ``excluded_paths`` is the already-loaded
    ``quickpipe.excluded_paths`` list consulted by the ``IPD-M114`` quick-pipeline advisory.
    """
    state_from_read_text = False
    if state is None:
        state = _cached_read_ipd_text(text)
        state_from_read_text = True
    if doc is None:
        doc = parse(
            text,
            state=state,
            _state_from_read_text=state_from_read_text,
            path=path,
        )
    # Legacy/grandfathered: a terminal-dir file evaluated without migration.
    # At post-transition, the just-transitioned plan is evaluated for S405 history agreement.
    if _is_terminal_dir(directory) and not legacy and checkpoint != "post-transition":
        if _m105_terminal_applies(doc, state=state, path=path):
            status = _plans._status_from_state(state)
            if status is None and getattr(state, "status", None):
                status = _plans.normalize_status(state.status)
            if status is not None:
                errs = S._check_path_status(status, directory)
                if errs:
                    diags = [
                        Diagnostic(0, 0, C_META_PATH, f"{me.field}: {me.message}")
                        for me in errs
                    ]
                    return LintResult(S.DISPOSITION_ERROR, diags)
        return LintResult(S.DISPOSITION_LEGACY, [])
    # Quarantined: metadata declares quarantine (nonterminal only; the trio is validated in metadata).
    if S.is_quarantined(doc.meta_fields) and not _is_terminal_dir(directory):
        return LintResult(S.DISPOSITION_QUARANTINED, [])

    diags: List[Diagnostic] = []  # type: ignore[no-redef]  # benign re-annotation in disjoint branch
    diags += check_metadata(doc, directory)
    diags += check_readiness_attestation(
        doc,
        state=state,
        history_loader=_history_loader,
        _fence_guard=state_from_read_text,
    )
    diags += check_readiness_required(
        doc, state=state, _fence_guard=state_from_read_text
    )
    diags += check_coverage_record(
        doc,
        text,
        state=state,
        history_loader=_history_loader,
        _fence_guard=state_from_read_text,
    )
    diags += check_headings(doc)
    diags += check_ids_and_bijection(doc)
    diags += check_states(doc)
    diags += check_gate_contract(doc)
    _oq_plan_id = (
        getattr(state, "id6", None) if state is not None else None
    ) or doc.meta_fields.get("Id")
    diags += check_open_questions(doc, enforce_v2=enforce_v2, plan_id=_oq_plan_id)
    diags += check_disguised_open_questions(doc, text, state=state)
    diags += check_size(doc)
    diags += check_checkpoint(
        doc,
        checkpoint,
        directory,
        state=state,
        history_loader=_history_loader,
        path=path,
        _fence_guard=state_from_read_text,
    )
    diags += check_orchestrator_rows(doc, text, checkpoint)
    scope_blocking, scope_advisory = check_scope_paths(
        doc, checkpoint, directory, state=state, _fence_guard=state_from_read_text
    )
    diags += scope_blocking
    prio_blocking, prio_advisory = check_plan_priority(
        doc, checkpoint, directory, state=state, _fence_guard=state_from_read_text
    )
    diags += prio_blocking
    wk_blocking, wk_advisory = check_plan_work_kind(
        doc, checkpoint, directory, state=state, _fence_guard=state_from_read_text
    )
    diags += wk_blocking
    dep_blocking, dep_advisory = check_item_dependencies(
        doc, checkpoint, directory, state=state, _fence_guard=state_from_read_text
    )
    diags += dep_blocking
    disposition = S.DISPOSITION_CONFORMING if not diags else S.DISPOSITION_ERROR
    advisories = (
        check_density(doc) + scope_advisory + prio_advisory + wk_advisory + dep_advisory
    )
    # research `22weq-nix66` / spec 8.2: followability guidance, ADVISORY-ONLY (maintainer 2026-11-08).
    advisories += check_followability(doc)
    advisories += _draft_ready_advisory(doc, text, checkpoint, state=state)
    advisories += _review_stale_advisory(doc, path, checkpoint)
    # citeanchor `99sok-xoj73` E-03/E-04: ADVISORY-ONLY by construction. It is appended to `advisories`
    # and NEVER to `diags`, so `disposition` (computed above) cannot see it and the exit status cannot
    # move. Date-gated inside the check itself, so a pre-cutover plan contributes nothing unless
    # requested on demand via `citation_anchors` (plan `98net-hur15` E-03).
    advisories += check_citation_anchors(
        doc, text, include_pre_cutover=citation_anchors, state=state, path=path
    )
    advisories += check_prose_dashes(text)
    advisories += check_quick_pipeline_fallback(
        doc, text, state=state, excluded_paths=excluded_paths
    )
    return LintResult(disposition, diags, advisories)


def check_quick_pipeline_fallback(
    doc: ParsedDoc,
    text: str,
    *,
    state: Optional[Any] = None,
    excluded_paths: Sequence[str] = (),
) -> List[Diagnostic]:
    """``IPD-M114``: one advisory per quick-pipeline admission rule a ``Pipeline: quick`` plan breaks.

    qpipe `90bof-xow27` E-04 (spec `96kuv-bif43` R-05, R-06). A plan admitted to the quick pipeline
    at creation can be edited afterwards; the edit is legal for a standard plan, so it must never
    fail lint. The finding is ADVISORY-ONLY: it tells the author the plan will take the standard
    pipeline, and every standard rule (for example ``IPD-Q501``) still applies unchanged.
    """
    if str(doc.meta_fields.get(S.META_PIPELINE, "")).strip() != S.PIPELINE_QUICK:
        return []
    from agent_workflows import quick_pipeline as _qp

    result = _qp.evaluate_plan_admission(
        text,
        state=state,
        excluded_paths=excluded_paths,
        open_questions=doc.open_questions,
        doc=doc,
    )
    return [
        Diagnostic(
            0,
            0,
            C_QUICK_PIPELINE_FALLBACK,
            f"Pipeline: quick fails admission rule {v.rule} ({v.rule_name}): {v.message}; "
            "this plan will take the standard pipeline",
        )
        for v in result.violations
    ]


# agentadhere Phase 1 (IPD 80raw-xed61 E-03; catalog invariant I-12): the same draft-ready nudge the
# check engine emits, surfaced as a PASSING advisory from `aw ipd lint --phase author` on a
# placeholder-free draft. Detect-and-nudge only (never flips status).
C_DRAFT_READY = "check.ipd-draft-ready-to-review"
C_REVIEW_STALE = "check.ipd-review-may-be-stale"


def _draft_ready_advisory(
    doc, text: str, checkpoint: str, *, state: Optional[Any] = None
) -> List[Diagnostic]:
    if checkpoint != "author":
        return []
    status = (doc.meta_fields.get("Status") or "").strip().lower()
    if status != "draft":
        return []
    try:
        from agent_workflows import ipd_authoring as _authoring

        if not _authoring.authoring_placeholders_resolved(text, state=state):
            return []
    except Exception:
        return []
    id6 = (doc.meta_fields.get("Id") or "").strip() or "<id6>"
    return [
        Diagnostic(
            0,
            0,
            C_DRAFT_READY,
            "draft has no remaining authoring placeholders; advance it with "
            f"`aw ipd set to-review {id6}`",
        )
    ]


def _plan_repo_root(path: Path) -> Path:
    """Find the owning repo root for a plan file, routing through record_owner_root (IPD 35mab-bop49, 84xug-zov18)."""
    scan_cache = _sel.current_scan_cache()
    parent_key = None
    if scan_cache is not None and not path.is_symlink():
        parent_key = ("ipd_lint._plan_repo_root", str(path.parent))
        cached = scan_cache.get(parent_key)
        if cached is not None:
            return cached

    try:
        resolved = path.resolve()
    except Exception:
        resolved = path

    from agent_workflows import project_context

    owner = project_context.record_owner_root(resolved)
    if owner is not None:
        result = owner
    else:
        result = resolved.parent
        for anc in resolved.parents:
            if (anc / ".aw").is_dir() or (anc / ".agents").is_dir():
                result = anc
                break
            if anc.name not in (".aw", ".agents"):
                comp_rec = anc / "records"
                if comp_rec.is_dir() and resolved.is_relative_to(comp_rec):
                    result = anc
                    break

    if scan_cache is not None and parent_key is not None:
        scan_cache[parent_key] = result
    return result


def _prewarm_review_staleness(paths: Sequence[Path]) -> None:
    """Pre-warm `plan_readiness.review_staleness_index` in bulk per git root.

    `ipd_lint.lint_file` calls `review_staleness_index(repo_root, [path])` per pending plan;
    pre-warming once across all pending plans replaces N per-file `git log` subprocesses with
    one batched `git log` call while populating the exact `_STALENESS_CACHE` keys read later.
    """
    if not paths:
        return
    try:
        from agent_workflows import project_context
        from agent_workflows.plan_readiness import review_staleness_index

        by_git_root: Dict[Path, List[Path]] = {}
        parent_git_root: Dict[Path, Optional[Path]] = {}
        for p in paths:
            try:
                rp = p.resolve()
            except OSError:
                continue
            par = rp.parent
            if par not in parent_git_root:
                owner = project_context.record_owner_root(rp)
                if owner is not None:
                    try:
                        ctx = project_context.resolve_project_context(
                            target_repo=str(owner)
                        )
                        if (
                            ctx.records_backend
                            != project_context.RecordsBackend.COMPANION.value
                        ):
                            parent_git_root[par] = None
                            continue
                    except Exception:
                        parent_git_root[par] = None
                        continue
                parent_git_root[par] = project_context.record_git_root(rp)
            git_root = parent_git_root[par]
            if git_root is not None:
                by_git_root.setdefault(git_root, []).append(p)
        for git_root, group in by_git_root.items():
            review_staleness_index(git_root, group)
    except Exception:
        pass


def _review_stale_advisory(
    doc: ParsedDoc, path: Optional[Path], checkpoint: str
) -> List[Diagnostic]:
    """Passing advisory when a reviewed/approved plan's review may be stale (rereview 45hes-hab67)."""
    if checkpoint not in ("author", "review-finalize"):
        return []
    if path is None:
        return []
    try:
        resolved_path = path.resolve()
    except Exception:
        return []

    from agent_workflows import project_context

    owner = project_context.record_owner_root(resolved_path)
    if owner is not None:
        try:
            ctx = project_context.resolve_project_context(target_repo=str(owner))
            if ctx.records_backend != project_context.RecordsBackend.COMPANION.value:
                return []
        except Exception:
            return []

    repo_root = project_context.record_git_root(resolved_path)
    if repo_root is None:
        return []

    try:
        from agent_workflows import review_basis as _rb
        from agent_workflows.plan_readiness import review_staleness_index

        stale_map = review_staleness_index(repo_root, [path])
        try:
            rel_posix = resolved_path.relative_to(repo_root).as_posix()
        except ValueError:
            rel_posix = path.as_posix()
        stale = stale_map.get(rel_posix)
        if not stale:
            return []
        id6 = (doc.meta_fields.get("Id") or "").strip() or "<id6>"
        reasons_text = ", ".join(stale.reasons)
        oq_text = f" ({', '.join(stale.question_ids)})" if stale.question_ids else ""
        short_hash = stale.reviewed_commit[:8]
        hint_host = _rb.rereview_host()
        return [
            Diagnostic(
                0,
                0,
                C_REVIEW_STALE,
                f"review may be stale: {reasons_text}{oq_text} since {short_hash}; "
                f"to re-review: aw {hint_host} review {id6} --yes",
            )
        ]
    except Exception:
        return []


def lint_file(
    path: Path,
    *,
    checkpoint: str = "author",
    legacy: bool = False,
    citation_anchors: bool = False,
    suppress_s408: bool = False,
    membership: Optional[Any] = None,
    membership_cache: Optional[Dict[str, Any]] = None,
    require_peers: bool = False,
) -> LintResult:
    text = path.read_text(encoding="utf-8")
    from agent_workflows import artifact_meta as _meta
    from agent_workflows import selectors as _selectors

    with _selectors.scan_once(), _meta.scan_once(), _meta.ephemeral_if_uninitialized():
        return _lint_file_impl(
            path,
            text,
            checkpoint=checkpoint,
            legacy=legacy,
            citation_anchors=citation_anchors,
            suppress_s408=suppress_s408,
            membership=membership,
            membership_cache=membership_cache,
            require_peers=require_peers,
        )


def _lint_file_impl(
    path: Path,
    text: str,
    *,
    checkpoint: str = "author",
    legacy: bool = False,
    citation_anchors: bool = False,
    suppress_s408: bool = False,
    membership: Optional[Any] = None,
    membership_cache: Optional[Dict[str, Any]] = None,
    require_peers: bool = False,
) -> LintResult:
    # Parse ONCE and share the parse with the pure linter below, so the repo-aware checks that follow
    # consume the already-parsed document instead of re-parsing the same text.
    tracked_state, tracked_ctx = _lookup_tracked_state(path)
    doc = parse(text, state=tracked_state, path=path)

    # Populate unified v2 + legacy open questions once before lint_text (spec 95cah-bic45 R-06),
    # keeping pure lint_text I/O-free while updating check_open_questions, check_checkpoint,
    # _merge_review_escalation, and _merge_durable_carrier together.
    oq_repo_root: Optional[Path] = None
    try:
        cand_root = _plan_repo_root(path)
        if cand_root is not None and (
            tracked_ctx is not None
            or (cand_root / ".aw").is_dir()
            or (cand_root / ".agents").is_dir()
            or (cand_root / "records").is_dir()
        ):
            oq_repo_root = cand_root
    except Exception:
        oq_repo_root = None

    if oq_repo_root is not None:
        try:
            from agent_workflows import open_questions as _oq

            unified_oqs = _oq.unified_open_questions(
                oq_repo_root,
                path,
                text,
                artifact_id=(
                    getattr(tracked_state, "id6", None)
                    if tracked_state is not None
                    else None
                ),
                project_context=tracked_ctx,
                parsed_open_questions=doc.open_questions,
            )
            doc = doc._replace(open_questions=unified_oqs)
        except Exception:
            pass

    # qpipe `90bof-xow27` E-04: load the guarded-path list only for a `Pipeline: quick` plan, so a
    # standard plan pays no config read. The reader never raises; a malformed shape warns to stderr.
    quick_excluded: Tuple[str, ...] = ()
    if oq_repo_root is not None and (
        str(doc.meta_fields.get(S.META_PIPELINE, "")).strip() == S.PIPELINE_QUICK
    ):
        from agent_workflows import config as _config

        quick_excluded = _config.quickpipe_excluded_paths(oq_repo_root)

    _history_cache: Dict[str, Optional[List[Dict[str, Any]]]] = {}

    def _load_tracked_history() -> Optional[List[Dict[str, Any]]]:
        if "events" in _history_cache:
            return _history_cache["events"]
        if tracked_state is None or not getattr(tracked_state, "id6", None):
            _history_cache["events"] = None
            return None
        try:
            from agent_workflows import artifact_meta as _meta

            evs = _meta.history(tracked_state.id6, project_context=tracked_ctx)
            _history_cache["events"] = evs
            return evs
        except Exception:
            _history_cache["events"] = None
            return None

    enforce_v2_oq = False
    if oq_repo_root is not None and not legacy and not _is_terminal_dir(_dir_of(path)):
        try:
            from agent_workflows import open_questions as _oq

            plan_date = doc.meta_fields.get("Date") or _resolve_state_date(
                tracked_state, path=path
            )
            enforce_v2_oq = _oq.plan_requires_v2_open_questions(oq_repo_root, plan_date)
        except Exception:
            enforce_v2_oq = False

    result = lint_text(
        text,
        checkpoint=checkpoint,
        directory=_dir_of(path),
        legacy=legacy,
        doc=doc,
        citation_anchors=citation_anchors,
        path=path,
        state=tracked_state,
        _history_loader=_load_tracked_history if tracked_state is not None else None,
        excluded_paths=quick_excluded,
        enforce_v2=enforce_v2_oq,
    )
    # ipddeps 75zec-yag10 (spec 2.9-2.11) & Set awfed Order 03 (88nir-mam44): RESOLUTION-level
    # Item-Dependencies checks run HERE via the ONE shared check_engine evaluator. Local
    # dangling/ambiguous/cycle/retired-target/missing stay gated to _DEP_BLOCKING_CHECKPOINTS so
    # `--phase author` draft behavior is unchanged, while federated peer verdicts
    # (undeclared-peer, ambiguous-peer, peer-unavailable, self-qualified) run across all
    # non-terminal checkpoints (including `author`) whenever the statement carries a qualifier.
    if checkpoint in _DEP_FEDERATED_CHECKPOINTS and result.disposition in (
        S.DISPOSITION_CONFORMING,
        S.DISPOSITION_ERROR,
    ):
        is_blocking_phase = checkpoint in _DEP_BLOCKING_CHECKPOINTS
        raw_dep_for_fed = _read_formatted_state_meta(
            tracked_state,
            "item_dependencies",
            doc,
            S.META_ITEM_DEPENDENCIES,
        )
        should_eval_deps = is_blocking_phase or (
            raw_dep_for_fed is not None and "/" in raw_dep_for_fed
        )
        if should_eval_deps:
            try:
                from agent_workflows import check_engine as _ce

                repo_root = _plan_repo_root(path)
                local_blocking_rules = {
                    S.RULE_IPD_DEP_DANGLING,
                    S.RULE_IPD_DEP_AMBIGUOUS,
                    S.RULE_IPD_DEP_CYCLE,
                    S.RULE_IPD_DEP_RETIRED_TARGET,
                    S.RULE_IPD_DEP_MISSING,
                }
                fed_blocking_rules = {
                    S.RULE_IPD_DEP_UNDECLARED_PEER,
                    S.RULE_IPD_DEP_AMBIGUOUS_PEER,
                }
                extra_blocking: List[Diagnostic] = []
                extra_advisory: List[Diagnostic] = []
                for d in _ce.evaluate_ipd_dependencies(
                    repo_root,
                    phase=checkpoint,
                    plans=[(path, text)],
                    require_peers=require_peers,
                ):
                    if d.rule in fed_blocking_rules:
                        extra_blocking.append(Diagnostic(0, 0, d.rule, d.detail))
                    elif d.rule == S.RULE_IPD_DEP_PEER_UNAVAILABLE:
                        if require_peers or d.severity == "error":
                            extra_blocking.append(Diagnostic(0, 0, d.rule, d.detail))
                        else:
                            extra_advisory.append(Diagnostic(0, 0, d.rule, d.detail))
                    elif d.rule == S.RULE_IPD_DEP_SELF_QUALIFIED:
                        extra_advisory.append(Diagnostic(0, 0, d.rule, d.detail))
                    elif is_blocking_phase and d.rule in local_blocking_rules:
                        extra_blocking.append(Diagnostic(0, 0, d.rule, d.detail))
                if extra_blocking or extra_advisory:
                    merged_diags = list(result.diagnostics) + extra_blocking
                    merged_advs = list(result.advisories) + extra_advisory
                    new_disp = (
                        S.DISPOSITION_ERROR if extra_blocking else result.disposition
                    )
                    result = LintResult(new_disp, merged_diags, merged_advs)
            except Exception:
                # Resolution is best-effort; a repo-scan failure never masks the pure lint result.
                pass
    result = _apply_legacy_format(path, result, checkpoint, doc)
    result = _merge_review_escalation(path, result, text, checkpoint, doc)
    result = _merge_durable_carrier(path, result, text, checkpoint, doc)
    result = _merge_setid_length_advisory(path, result, doc)
    result = _merge_orchestrator_readiness(
        path,
        result,
        text,
        checkpoint,
        doc,
        suppress_s408=suppress_s408,
        membership=membership,
        membership_cache=membership_cache,
    )
    if citation_anchors:
        existing = {(a.line, a.col, a.code, a.message) for a in result.advisories}
        extra_adv = [
            a
            for a in check_citation_anchors(doc, text, include_pre_cutover=True)
            if (a.line, a.col, a.code, a.message) not in existing
        ]
        if extra_adv:
            result = LintResult(
                result.disposition,
                list(result.diagnostics),
                list(result.advisories) + extra_adv,
            )
    return result


#: legacyfin `60vux-heg35` E-07: the advisory a legacy-format pending plan carries, so the downgrade from
#: the full check is always visible rather than silent.
C_LEGACY_FORMAT = "IPD-L001"

#: The checkpoints at which a legacy-format plan is judged by the reduced check: the gates that block
#: taking an already-approved plan to executed (`aw ipd begin`, `aw ipd finalize` before and after
#: its move; a full-format post-transition check would leave the move committed-incomplete).
#: Authoring and review keep the full check, because a plan being authored or reviewed TODAY should
#: meet today's format.
_LEGACY_FORMAT_CHECKPOINTS = frozenset(
    ("pre-execution", "pre-transition", "post-transition")
)

#: Metadata fields the reduced check still requires: the identity handle every lifecycle verb needs,
#: the status the gates read, and the date that decides the plan is legacy at all.
_LEGACY_REQUIRED_FIELDS = frozenset(("Id", "Status", "Date"))

#: Codes that describe FORMAT the plan predates rather than STATE it records, dropped for a legacy
#: plan. Everything else (status validity, E/V state at the checkpoint, open blocking questions,
#: dependency resolution, scope rules on a declared Scope-Paths) is kept.
_LEGACY_FORMAT_CODES = frozenset(
    (
        C_HEADING_ORDER,
        C_HEADING_MISSING,
        C_HEADING_DUP,
        C_EXEC_PLACEMENT,
        C_VALID_PLACEMENT,
        C_ID_GRAMMAR,
        C_ID_FAMILY,
        C_BIJECTION,
        C_WATERMARK,
        C_READINESS_REQUIRED,
        C_PRIORITY,
        C_WORK_KIND,
        C_SIZE,
        C_SIZE_DENSITY,
        C_NAME,
        C_META_UNKNOWN,
    )
)


def _is_legacy_format_diag(d: Diagnostic) -> bool:
    if d.code in _LEGACY_FORMAT_CODES:
        return True
    field = d.message.split(":", 1)[0].strip()
    if d.code == C_META_MISSING:
        return field not in _LEGACY_REQUIRED_FIELDS
    # Scope-Paths missing is a format gap; an INVALID declared Scope-Paths is not (kept).
    if d.code == C_SCOPE_PATHS:
        return "missing" in d.message or "required" in d.message
    # IPD-M104: drop only the Approval-required clause; an invalid Status/Kind value is kept.
    if d.code == C_META_FIELD:
        return field == "Approval" and "required" in d.message
    return False


#: The old format annotated header values in place: `- Status: approved (2026-09-25; executing)` and
#: `- Date: 2026-09-14 20:10` (legacyfin `75wun-hin58` E-01). The leading token / leading date is what the
#: field MEANT, so the reduced check judges that and leaves the annotation as written.
_LEGACY_DATE_PREFIX_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})(?:[ T]\S.*)?$")


def _legacy_leading_status(raw: Optional[str]) -> Optional[str]:
    """The recognized status an annotated legacy value leads with, or None.

    `approved (2026-09-25; executing)` -> `approved`; `reviewed (re-reviewed ...)` -> `reviewed`. The
    token is case-folded, stripped of trailing punctuation and passed through the board's legacy map
    (`plans.normalize_status`), so the reading matches what `aw ipd board` already shows.
    """

    if not raw:
        return None
    m = re.match(r"\s*([A-Za-z][A-Za-z-]*)", raw)
    if not m:
        return None
    token = _plans.normalize_status(m.group(1))
    return token if token in S.RECOGNIZED_STATUS else None


def _is_legacy_annotation_diag(
    d: Diagnostic, doc: ParsedDoc, leading_status: Optional[str]
) -> bool:
    """True for an `IPD-M104` that only objects to an in-place annotation (legacyfin `75wun-hin58` E-01).

    Three cases, each judged on what the annotation leaves intact:
    * `Status` unrecognized, when the value LEADS with a recognized status;
    * `Date` not ISO, when the value LEADS with a valid ISO calendar date (`2026-09-14 20:10`);
    * `Approval must be absent`, when the leading status is `approved`.
    A value that leads with nothing recognizable still refuses with the existing message.
    """

    if d.code == C_CHECKPOINT:
        # The coarse status rule judged the RAW annotated value; the caller re-judges the leading
        # token and appends its own `IPD-S404` if THAT is incompatible.
        raw = (doc.meta_fields.get("Status") or "").strip()
        return (
            leading_status is not None
            and leading_status != raw
            and f"status '{raw}' is incompatible" in d.message
        )
    if d.code != C_META_FIELD:
        return False
    field = d.message.split(":", 1)[0].strip()
    if field == "Status":
        return leading_status is not None
    if field == "Date":
        m = _LEGACY_DATE_PREFIX_RE.match((doc.meta_fields.get("Date") or "").strip())
        if not m:
            return False
        try:
            datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            return False
        return True
    if field == S.META_APPROVAL and "must be absent" in d.message:
        return leading_status in S.READY_TO_EXECUTE
    return False


#: legacyfin `75wun-hin58` E-03: the advisory naming a MISSING plan-format cutover.
C_LEGACY_NO_CUTOVER = "IPD-L002"


def _with_no_cutover_advisory(repo_root: Path, result: LintResult) -> LintResult:
    """Add `IPD-L002` when format-only findings fire in a repo with NO `ipd_plan_format` cutover.

    Advisory only (the disposition is unchanged): the strict check is the correct fail-closed answer
    when the boundary is unknown, but without this line an operator sees 34 format findings on a
    plan written years before the format and no hint that one `aw install` would stamp the boundary.
    """

    if not any(_is_legacy_format_diag(d) for d in result.diagnostics):
        return result
    try:
        from agent_workflows import config as _config

        if _config.resolve_cutover_date(repo_root, "ipd_plan_format"):
            return result
    except Exception:
        return result
    advisory = Diagnostic(
        0,
        0,
        C_LEGACY_NO_CUTOVER,
        "this repository has no `ipd_plan_format` cutover in .aw/config/project.json, so no plan "
        "is judged by the reduced legacy check. If this plan predates agent-workflows in this "
        "repository, run `aw install` (it stamps the cutovers) and lint again.",
    )
    return LintResult(
        result.disposition,
        list(result.diagnostics),
        list(result.advisories) + [advisory],
    )


def _apply_legacy_format(
    path: Path, result: LintResult, checkpoint: str, doc: ParsedDoc
) -> LintResult:
    """Judge a legacy pending plan by the format it was written in (legacyfin `60vux-heg35` E-07).

    Applies when the plan sits in a NON-terminal directory, the checkpoint is a lifecycle gate
    (`pre-execution`/`pre-transition`), and its `- Date:` predates this repository's stamped
    `ipd_plan_format` cutover. Terminal plans already take the `DISPOSITION_LEGACY` short-circuit.
    Drops the format-only codes and records one `IPD-L001` advisory; if nothing else remains the plan
    is conforming. A plan dated on or after the cutover, or a repo with no stamped cutover, is
    untouched (fail closed).

    STATED LIMIT: the reduced check proves the state the plan RECORDS. A legacy plan with no E/V
    leaves at all passes the pre-transition state rule vacuously; it never itemized its work, and no
    after-the-fact check can supply that.
    """

    if checkpoint not in _LEGACY_FORMAT_CHECKPOINTS:
        return result
    if result.disposition not in (S.DISPOSITION_CONFORMING, S.DISPOSITION_ERROR):
        return result
    # Terminal plans take the `DISPOSITION_LEGACY` short-circuit at every other checkpoint; only the
    # post-transition check (the one finalize runs on the moved file) reaches here for them.
    if _is_terminal_dir(_dir_of(path)) and checkpoint != "post-transition":
        return result
    try:
        from agent_workflows import config as _config

        repo_root = _plan_repo_root(path)
        legacy = _config.plan_predates_cutover(
            repo_root, "ipd_plan_format", doc.meta_fields.get("Date")
        )
    except Exception:
        return result
    if not legacy:
        return _with_no_cutover_advisory(repo_root, result)
    leading_status = _legacy_leading_status(doc.meta_fields.get("Status"))
    kept = [
        d
        for d in result.diagnostics
        if not _is_legacy_format_diag(d)
        and not _is_legacy_annotation_diag(d, doc, leading_status)
    ]
    # An ANNOTATED status (`approved (2026-09-25; executing)`) failed the checkpoint's coarse status
    # rule on its raw value; judge the rule again on the leading token the old format meant.
    if (
        leading_status
        and leading_status != (doc.meta_fields.get("Status") or "").strip()
    ):
        if not S.checkpoint_allows_status(checkpoint, leading_status, _dir_of(path)):
            kept.append(
                Diagnostic(
                    0,
                    0,
                    C_CHECKPOINT,
                    f"status '{leading_status}' is incompatible with checkpoint '{checkpoint}'",
                )
            )
    advisory = Diagnostic(
        0,
        0,
        C_LEGACY_FORMAT,
        "legacy plan format: dated before this repo's plan-format cutover, so the reduced check "
        "applies (format fields and headings added since are not required; recorded state, Id and "
        "Status still are)",
    )
    disposition = S.DISPOSITION_ERROR if kept else S.DISPOSITION_CONFORMING
    return LintResult(disposition, kept, list(result.advisories) + [advisory])


def _merge_orchestrator_readiness(
    path: Path,
    result: LintResult,
    text: str,
    checkpoint: str,
    doc: ParsedDoc,
    *,
    suppress_s408: bool = False,
    membership: Optional[Any] = None,
    membership_cache: Optional[Dict[str, Any]] = None,
) -> LintResult:
    """IPD-S408: orchestrator review readiness (spec 76hik-sih74 2.5d)."""
    if suppress_s408:
        return result
    if checkpoint not in ("review-finalize", "pre-execution", "author"):
        return result
    if doc.meta_fields.get("Kind") != S.KIND_ORCHESTRATOR:
        return result
    if _is_terminal_dir(_dir_of(path)):
        return result

    try:
        from agent_workflows import orchestrator_readiness as _orch_readiness

        repo_root = _plan_repo_root(path)

        active_membership = membership
        if active_membership is None and membership_cache is not None:
            raw_set = (doc.meta_fields.get("Set") or "").strip()
            setid = raw_set.split("(")[0].strip().split()[0].strip() if raw_set else ""
            active_membership = membership_cache.get(setid)

        ready_res = _orch_readiness.review_readiness(
            repo_root, path, ask=False, membership=active_membership
        )
        note_advisories = [
            Diagnostic(0, 0, C_ORCH_NOT_READY, note)
            for note in getattr(ready_res, "notes", ())
        ]
        if not ready_res.ready:
            s408_diags = []
            for f in ready_res.findings:
                concrete_remedy = (
                    f.remedy.replace("<id6>", f.subject) if f.subject else f.remedy
                )
                if concrete_remedy and concrete_remedy in f.detail:
                    diag_msg = f"{f.code} ({f.subject}): {f.detail}"
                else:
                    diag_msg = (
                        f"{f.code} ({f.subject}): {f.detail}; remedy: {concrete_remedy}"
                    )
                s408_diags.append(Diagnostic(0, 0, C_ORCH_NOT_READY, diag_msg))
            if checkpoint in ("review-finalize", "pre-execution"):
                return LintResult(
                    S.DISPOSITION_ERROR,
                    list(result.diagnostics) + s408_diags,
                    list(result.advisories) + note_advisories,
                )
            elif checkpoint == "author":
                return LintResult(
                    result.disposition,
                    list(result.diagnostics),
                    list(result.advisories) + s408_diags + note_advisories,
                )
        elif note_advisories:
            return LintResult(
                result.disposition,
                list(result.diagnostics),
                list(result.advisories) + note_advisories,
            )
    except Exception:
        pass
    return result


def _merge_setid_length_advisory(
    path: Path, result: LintResult, doc: ParsedDoc
) -> LintResult:
    """Merge the 15-24 setid-length ADVISORY into a LintResult (setidlen `90noc-joc23` E-05, catalog I-17).

    THIS LIVES IN ``lint_file`` FOR THE SAME CORRECTNESS REASON its two siblings above do, not as a
    style choice: the pre-cutover boundary is per-repository, read from
    ``.aw/config/project.json`` via ``config.get_setid_policy``, and that is I/O, while ``lint_text``
    is PURE by documented contract. A text-only ``lint_text`` call therefore CANNOT report this
    advisory, exactly as it cannot report the review-escalation or durable-carrier rules, and a test
    that got this out of ``lint_text`` would prove the read had leaked into the pure path.

    ADVISORY ONLY, NEVER GATING. It is appended to ``LintResult.advisories`` and never to
    ``diagnostics``, so the disposition stays ``conforming`` and the exit status cannot move. The ERROR
    tier is a different mechanism entirely (``ipd_schema.validate_metadata`` -> ``IPD-M109``), which is
    why this function handles the warn band ALONE and returns untouched when the setid is over the
    maximum: emitting both would report one setid twice for one fix.

    A PRE-CUTOVER PLAN IS SUPPRESSED, NOT DOWNGRADED, borrowing the precedent recorded verbatim at
    ``CITATION_ANCHOR_CUTOVER_DATE``: a downgrade is a NO-OP for a rule that is already advisory in
    both tiers, and mass advisories on plans nobody is editing are ones every reader learns to skip.
    MEASURED AT EXECUTION (2026-09-23): ZERO pending plans carry a setid over 14 (44 do
    repository-wide, 43 in ``executed/`` and 1 in ``not-executed/``), so this advisory fires on NOTHING
    in the live corpus today. That is the intended prospective outcome, not a failure to find anything,
    and it is why its test must use a FIXTURE.
    """
    if result.disposition not in (S.DISPOSITION_CONFORMING, S.DISPOSITION_ERROR):
        return result  # legacy / quarantined: leave the grandfathered disposition alone
    raw = doc.meta_fields.get("Set")
    if not raw:
        return result
    setid = str(raw).split("(")[0].strip().split(" ")[0].strip()
    if not setid:
        return result
    try:
        from agent_workflows import config as _config

        repo_root = _plan_repo_root(path)
        policy = _config.get_setid_policy(repo_root)
        if policy.tier_for(setid) != "warning":
            # None -> conformant; "error" -> already reported as IPD-M109 by the schema.
            return result
        # The plan's OWN date decides grandfathering (plan `90noc-joc23` OQ-04): a setid is a SHARED label
        # spanning artifacts with different dates, so only the artifact carries a well-defined one.
        # Mirrors `_citation_anchor_applies`: an unparseable date is treated as PRE-cutover, because
        # `IPD-M101` already owns the missing-`Date` complaint and this rule must not invent a second
        # consequence for it.
        date_raw = doc.meta_fields.get("Date")
        compact = None
        if date_raw:
            dm = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", str(date_raw).strip())
            if dm is not None:
                compact = "{0}{1}{2}".format(*dm.groups())
        if not policy.applies_to_artifact_date(compact):
            return result
        advisory = Diagnostic(
            0,
            1,
            C_SETID_LENGTH,
            f"Set: setid {setid!r} is {len(setid)} characters; <= {policy.warn_length} is strongly "
            f"preferred (over {policy.max_length} is refused)",
        )
        return LintResult(
            result.disposition,
            list(result.diagnostics),
            list(result.advisories) + [advisory],
        )
    except Exception:
        # Consistent with both sibling merge blocks: a repo/config read failure never masks the pure
        # lint result.
        return result


# revgate Order 02 (12qof-dog93 E-02): the review-escalation rule at the two checkpoints where it matters.
#
# `review-finalize` is where the reviewer is finishing (the moment to demand the escalation) and
# `pre-execution` is the last gate before work starts. `pre-transition` is deliberately EXCLUDED: by
# the time a plan is finalizing, execution already happened, so a gating finding needed to stop it
# earlier - blocking there would only strand a completed plan.
_REVIEW_ESCALATION_CHECKPOINTS = frozenset(("review-finalize", "pre-execution"))


def _merge_review_escalation(
    path: Path, result: LintResult, text: str, checkpoint: str, doc: ParsedDoc
) -> LintResult:
    """Merge `check.review-finding-unescalated` diagnostics into a LintResult (12qof-dog93 E-02).

    THIS LIVES IN ``lint_file``, NOT ``lint_text``, and that placement is load-bearing. ``lint_text``
    is PURE by documented contract ("Pure: no I/O", :func:`lint_text`), and a plan's findings live in
    a SEPARATE FILE under ``.aw/records/reviews/``, so this check cannot be performed there without
    breaking that contract. The established precedent is exact: the Item-Dependencies RESOLUTION
    checks were moved to ``lint_file`` for the same reason (see the comment above, "lint_text is
    PURE, so it only performs the SYNTAX-level checks here").

    The consequence is intended and is asserted by the tests: a text-only ``lint_text`` call CANNOT
    report this rule, because it cannot see the separate artifact.

    Delegates to the ONE shared evaluator (``check_engine.evaluate_review_finding_escalation``) so
    the checkpoint gate and ``aw check`` cannot disagree. Reuses the ALREADY-PARSED
    ``doc.open_questions`` list rather than re-parsing the plan.
    """
    if checkpoint not in _REVIEW_ESCALATION_CHECKPOINTS:
        return result
    if result.disposition not in (S.DISPOSITION_CONFORMING, S.DISPOSITION_ERROR):
        return result  # legacy / quarantined: leave the grandfathered disposition alone
    try:
        from agent_workflows import check_engine as _ce

        repo_root = _plan_repo_root(path)
        extra = [
            Diagnostic(0, 1, d.rule, d.detail)
            for d in _ce.evaluate_review_finding_escalation(
                repo_root,
                plan_path=path,
                plan_text=text,
                open_questions=doc.open_questions,
            )
        ]
        if extra:
            return LintResult(
                S.DISPOSITION_ERROR,
                list(result.diagnostics) + extra,
                list(result.advisories),
            )
    except Exception:
        # Consistent with the sibling resolution block: a repo-scan failure never masks the pure lint
        # result. NOTE this is NOT the fail-open path for a malformed artifact - that case is an
        # explicit reported branch inside the evaluator (E-07(b)), so a bad review file produces a
        # finding here rather than being swallowed.
        pass
    return result


# durablecapture Order 01 (`77fuj-dij49`) E-03: the durable-carrier rule at the ONE checkpoint that matters.
#
# `pre-transition` ONLY, and the asymmetry with `_REVIEW_ESCALATION_CHECKPOINTS` directly above is
# DELIBERATE rather than an inconsistency to be "fixed" later. That set EXCLUDES `pre-transition`
# because "blocking there would only strand a completed plan": a gating review finding needed to stop
# work BEFORE it started. This rule does the exact opposite for the opposite reason: the transition to
# `executed` is the precise moment an uncarried obligation VANISHES (`attention_contract._PLANS_MAP`
# maps `executed` -> `done`), so the claim of doneness is the only place the question can be asked. One
# set excludes the phase the other requires, and both are right about their own concern.
#
# `review-finalize` IS INCLUDED (backlog `39xuq-xoh99`, 2026-11-14) because the review-lane integration gate
# (`runner_shared.check_review_lane_artifacts`) already demands a carrier at the moment a review
# merges, and that refusal is terminal. With the rule absent here, the reviewer's own
# `aw ipd lint --phase review-finalize` reported clean on a plan the gate then refused, so the whole
# review was wasted (run-20261114T011656Z-594596: 85quk-mut12 OQ-08, 69wib-tex39 OQ-05). The checker and the
# gate must ask the same question. Measured before widening: 0 of 209 pending plans fail at
# review-finalize, because the 664 rows of 2026-09-18 are grandfathered (pre-cutover `info`).
#
# DO NOT WIDEN THIS TO `author`/`pre-execution`. `author` would demand a carrier for a row a plan is
# still drafting, which is the mass-failure E-05 exists to avoid; `pre-execution` follows a passing
# `review-finalize`, so it adds no protection.
#
# THE EXISTING `pre-execution` BLOCKING-OQ CHECK IS UNTOUCHED. Its exclusion from `pre-transition` is
# deliberate and documented (`check_checkpoint`), and this item ADDS a different question at a different
# phase rather than relocating an existing one. Two gates, two questions.
_CARRIER_CHECKPOINTS = frozenset(("review-finalize", "pre-transition"))


def _merge_durable_carrier(
    path: Path, result: LintResult, text: str, checkpoint: str, doc: ParsedDoc
) -> LintResult:
    """Merge `check.ipd-uncarried-obligation` diagnostics into a LintResult (durablecapture `77fuj-dij49`).

    THIS LIVES IN ``lint_file``, NOT ``check_checkpoint``/``lint_text``, and that placement is a
    CORRECTNESS CONSTRAINT rather than a preference. ``lint_text`` is PURE by documented contract
    ("Pure: no I/O", :func:`lint_text`), and this rule RESOLVES a carrier id6 against the backlog and
    plans trees, which is I/O. The repository has already made this exact move twice with the reason
    recorded: the Item-Dependencies RESOLUTION checks and :func:`_merge_review_escalation` both sit
    here. This function follows the latter's shape exactly: gate on a checkpoint frozenset, skip
    legacy/quarantined dispositions, reuse the ALREADY-PARSED ``doc`` rather than re-parsing, and
    delegate to the ONE shared evaluator.

    THE CONSEQUENCE IS INTENDED AND IS ASSERTED BY THE TESTS: a text-only ``lint_text`` call CANNOT
    report this rule, exactly as it cannot report the review-escalation rule today. A test that got
    this rule out of ``lint_text`` would prove the predicate had been wired into the pure path.

    Only a FAILING (non-advisory) verdict blocks. A grandfathered pre-cutover plan yields an
    `info`-severity Drift from the evaluator, which is surfaced as an ADVISORY here and never flips the
    disposition, so the 106 pending plans that predate this rule still lint conforming.
    """
    if checkpoint not in _CARRIER_CHECKPOINTS:
        return result
    if result.disposition not in (S.DISPOSITION_CONFORMING, S.DISPOSITION_ERROR):
        return result  # legacy / quarantined: leave the grandfathered disposition alone
    try:
        from agent_workflows import check_engine as _ce

        repo_root = _plan_repo_root(path)
        blocking: List[Diagnostic] = []
        advisory: List[Diagnostic] = []
        for d in _ce.evaluate_durable_carrier(
            repo_root,
            plan_path=path,
            plan_text=text,
            open_questions=doc.open_questions,
        ):
            diag = Diagnostic(0, 1, d.rule, d.detail)
            (advisory if d.severity == "info" else blocking).append(diag)
        if blocking:
            return LintResult(
                S.DISPOSITION_ERROR,
                list(result.diagnostics) + blocking,
                list(result.advisories) + advisory,
            )
        if advisory:
            return LintResult(
                result.disposition,
                list(result.diagnostics),
                list(result.advisories) + advisory,
            )
    except Exception:
        # Consistent with both sibling merge blocks: a repo-scan failure never masks the pure lint
        # result. NOTE this is NOT a fail-open path for a malformed CARRIER reference - that case is an
        # explicit reported branch inside `evaluate_carrier_obligation`, so a bad id6 produces a finding
        # here rather than being swallowed.
        pass
    return result


# --------------------------------------------------------------------------------------
# CLI (wired from cli.py `aw ipd lint`)
# --------------------------------------------------------------------------------------

BOUNDARY_TEXT = (
    "aw ipd lint is DETERMINISTIC and READ-ONLY: it checks IPD structure and state only "
    "(no model, no network, no writes). A passing lint does NOT establish semantic coverage, "
    "correctness, meaningful atomicity, evidence sufficiency, truthful blocking classification, "
    "or successful execution; those remain the semantic reviewer's job."
)


# citeanchor `99sok-xoj73` E-05: the advisory codes whose text is printed in DEFAULT human output.
#
# WHY THIS EXISTS. Without it, E-03 would ship a nudge that nudges nobody. The per-advisory render
# lines below are gated `if has_adv and detail`, where `detail` comes from `--detail`/`--long`; with no
# flag the entire finding collapses into the single word `advisory` in the status line, carrying NO
# code and NO message. Measured on the one pending plan then carrying advisories (`25fuk-xir76`, two
# `IPD-Z602` findings): the default invocation printed one line ending `advisory` and zero finding
# lines. An author who does not know to pass a flag they have no reason to suspect learns nothing, and
# the whole premise of the scaffold line is that the author MEETS the rule.
#
# DELIBERATELY NARROW, AND THE NARROWNESS IS THE POINT. Only the codes listed here become verbose by
# default. `IPD-Z602`'s existing default-quiet behavior is unchanged, because making EVERY advisory
# verbose by default would change unrelated output for every plan in the tree - a separate decision
# with its own blast radius. Adding a code here is a deliberate act; do not widen it to a blanket.
#
# THIS CHANGES ONLY WHAT IS PRINTED. Exit status and disposition do not move (an advisory never
# reaches `diagnostics`), and the `--agent`/`--json` paths already emit every advisory unconditionally
# with `severity: "info"`, so they need no change and must not gain one.
_ALWAYS_VISIBLE_ADVISORY_CODES = frozenset(
    (
        C_CITATION_ANCHOR,
        C_PROSE_DASH,
        C_FOLLOWABLE,
        C_QUICK_PIPELINE_FALLBACK,
        C_ORCH_NOT_READY,
        S.RULE_IPD_DEP_UNRESOLVED,
        S.RULE_IPD_DEP_PEER_UNAVAILABLE,
        S.RULE_IPD_DEP_SELF_QUALIFIED,
    )
)


def _visible_advisories(advisories: List[Diagnostic], detail: bool) -> List[Diagnostic]:
    """The advisories to print in human mode: all of them with ``--detail``, else only the
    always-visible codes (citeanchor `99sok-xoj73` E-05)."""
    if detail:
        return list(advisories)
    return [a for a in advisories if a.code in _ALWAYS_VISIBLE_ADVISORY_CODES]


def _iter_plan_files(root: Path) -> Tuple[Optional[Path], List[Path]]:
    # Layout-aware (IPD awretrofit Order 01, 65nuc-huf32 Order 01): resolve .aw/records/plans
    # with an in-tree fallback rung and a legacy .agents/plans read-fallback.
    # Why the in-tree fallback rung exists: for an unconfigured target repo lacking
    # .aw/config/project.json, resolve_record_path defaults records_backend to 'home'
    # (provenance builtin_defaults), returning an out-of-tree path under ~/.aw/projects/
    # that does not exist on disk. When resolve_record_path succeeds with a non-existent
    # path, we fall back to <root>/.aw/records/plans before trying legacy <root>/.agents/plans,
    # avoiding a false-pass where plans inside <root> are missed.
    from agent_workflows.record_producers import resolve_record_path

    base: Optional[Path] = None
    try:
        resolved = resolve_record_path("plans", target_repo=str(root))
        if resolved.is_dir():
            base = resolved
    except Exception:
        pass

    if base is None:
        from agent_workflows.project_context import project_records_dir

        in_tree = project_records_dir(root) / "plans"
        if in_tree.is_dir():
            base = in_tree
        elif (root / ".agents" / "plans").is_dir():
            base = root / ".agents" / "plans"

    if base is None or not base.is_dir():
        return None, []

    files = sorted(
        p for p in base.rglob("*.md") if p.name not in layout.RECORD_SCAN_SKIP_NAMES
    )
    return base, files


def _default_pending_files() -> List[Path]:
    """awlintmulti Order 01: every pending plan across both pending dirs (.aw/records/plans/pending
    and legacy .agents/plans/pending), excluding README/INDEX/STATUS sentinels."""
    from pathlib import Path as _P
    from agent_workflows.project_context import project_records_dir

    roots = [
        project_records_dir(Path(".")) / "plans" / "pending",
        _P(".agents") / "plans" / "pending",
    ]
    out: List[Path] = []
    for r in roots:
        if r.is_dir():
            for p in sorted(r.rglob("*.md")):
                if p.name not in layout.RECORD_SCAN_SKIP_NAMES:
                    out.append(p)
    return out


def run_lint(args: argparse.Namespace) -> int:
    """Entry point for `aw ipd lint`. Returns the process exit code (0/1/2)."""
    from agent_workflows.renderers import get_renderer
    from agent_workflows.result_types import (
        CommandResult,
        Evidence,
        select_output,
    )
    from agent_workflows.result_types import (
        Diagnostic as OutDiag,
    )

    checkpoint = getattr(args, "phase", None) or "author"
    ctx = select_output(args)
    if checkpoint not in S.CHECKPOINTS:
        err_msg = f"unknown --phase '{checkpoint}'"
        if ctx.is_agent or ctx.is_json:
            res = CommandResult(
                command="ipd lint",
                status="cannot-run",
                exit_code=2,
                summary=err_msg,
            )
            return get_renderer(ctx).emit(res, ctx)
        print(f"error: {err_msg}")
        return 2

    legacy = getattr(args, "legacy", False)
    detail = getattr(args, "detail", False) or getattr(args, "long", False)
    citation_anchors = getattr(args, "citation_anchors", False)
    require_peers = bool(getattr(args, "require_peers", False))
    term = Term(color=False if getattr(args, "no_color", False) else None)

    def _format_lint_line(path: Path, disp: str, has_advisories: bool = False) -> str:
        from agent_workflows import artifact_meta as _meta
        from agent_workflows import attention as _att

        st, _st_ctx = _lookup_tracked_state(path)
        if st is None:
            raw_text = ""
            try:
                raw_text = path.read_text(encoding="utf-8")
            except OSError:
                pass
            st = _meta.read_text(raw_text, record_type="ipd")

        # THE `- Status:` COLUMN IS LIFECYCLE and routes through the SHARED resolver (plan `98doy-rax27`
        # E-03, spec `40guz-bip54` R10.3). This is the only lifecycle `status_256` call in this module; the
        # DISPOSITION column below is a different vocabulary and is handled separately.
        raw_stat = (
            getattr(st, "legacy_raw_status", None)
            or getattr(st, "status", None)
            or getattr(st, "loose_status", None)
        )
        status_word = (
            str(raw_stat).strip().split()[0].lower()
            if (raw_stat and str(raw_stat).strip())
            else "draft"
        )
        status_resolved = _T.resolve_lifecycle(_LS.FAMILY_PLANS, status_word)
        # PADDED BY VISIBLE COLUMNS (Section 9.4), never by `len()` on styled text. The glyph is
        # carried inside this column ahead of the word, as `attention.py` does, so the column ORDER
        # and COUNT are unchanged and only this column widens 12 -> 15.
        status_marker = term.format_lifecycle_marker(status_resolved, width=2)
        status_padded = (
            status_marker
            + " "
            + _T.pad_visible(
                term.style_lifecycle_text(status_word, status_resolved), 12
            )
        )

        st_fields = getattr(st, "fields", None)
        if not isinstance(st_fields, dict):
            st_fields = {}
        raw_prio = st_fields.get("priority")
        priority = (
            str(raw_prio).strip().split()[0].lower()
            if (raw_prio and str(raw_prio).strip())
            else None
        )

        raw_br = st_fields.get("blocks_release") or getattr(
            st, "loose_blocks_release", None
        )
        blocks_release = (
            str(raw_br).strip()
            if (raw_br and len(str(raw_br).strip().split()) == 1)
            else None
        )

        prio_txt = ""
        if priority:
            pcode = {"high": 196, "medium": 214, "low": 244}.get(priority, 244)
            prio_txt = "  " + (
                term.color256(f"[{priority}]", pcode, bold=True)
                if getattr(term, "color", False)
                else f"[{priority}]"
            )

        blocking_txt = ""
        if blocks_release:
            blocking_txt = "  " + (
                term.color256("[blocking]", 196, bold=True)
                if getattr(term, "color", False)
                else "[blocking]"
            )

        lead = ">  " if blocks_release else "   "
        # PLAIN TYPE WORD (criterion A10, Section 9.1) - same removal as `status_set.py` and
        # `attention.py`; see the note there for why Section 11 item 5's path-segment exemption does
        # not cover a bare type word.
        type_word = "plan"
        type_prefix = type_word + (" " * max(0, 10 - len(type_word))) + "  "
        stem = _att._identity_stem(str(path))
        disp_word = (
            "advisory"
            if (disp == S.DISPOSITION_CONFORMING and has_advisories)
            else disp
        )
        # THE DISPOSITION COLUMN IS A MIXED VOCABULARY AND IS CONVERTED BY VALUE, NOT WHOLESALE
        # (plan `98doy-rax27` E-03, recorded decision; spec `40guz-bip54` Section 7.2 and D15).
        #
        # THE DECISION: route ONLY `quarantined` through the shared resolver and leave `conforming`,
        # `advisory`, `legacy/not evaluated` and `error` on the generic `status_256` palette they use
        # today. The column holds FIVE words (`ipd_schema.DISPOSITIONS` plus the derived `advisory`),
        # of which exactly ONE is a value spec Section 7.2 claims. Converting the column WHOLESALE
        # would route four generic command outcomes through the lifecycle resolver, which R10.3
        # forbids in terms ("Generic `Term` outcomes such as command-level OK, WARN, and FAIL remain
        # valid and are outside this spec"), and would render each as `?` via criterion A20's unknown
        # path. Leaving the column ENTIRELY generic would leave a spec-claimed value unconverted and
        # make criterion A17 unsatisfiable for this view. So the split is by VALUE.
        #
        # THE COST IS REAL AND THE GLYPH IS WHAT PAYS IT. `quarantined` renders 214 (orange) today,
        # and the spec's `parked` stage is gray 244 - which is ALSO where `legacy/not evaluated`
        # already lands (it has no `ROLE_COLOR_256` entry and falls back to 244). So adopting the
        # spec color alone would make a quarantined plan nearly indistinguishable from an unevaluated
        # one, cutting against Section 7.2's own stated reason for listing it ("the lint view must
        # show it without calling it a pass"). The `◇` glyph is therefore LOAD-BEARING here, not
        # decorative: it is the cue that survives the shared color, and it is emitted unconditionally
        # for this value. Criterion A11 keeps it present with color off, and Section 11 item 2's
        # redundancy rule is what makes that sufficient.
        #
        # READ AS A CONDITION, NOT AS A STATUS (D15). `quarantined` is carried by the `- Quarantine:`
        # FIELD (`ipd_schema.is_quarantined`, consulted at `_with_name_check`), never by a `- Status:`
        # value, so it is passed as `condition=` and reaches Section 8's condition rung. Do NOT start
        # reading it from `- Status:`: no plan's status can hold it.
        if disp_word == S.DISPOSITION_QUARANTINED:
            disp_resolved = _T.resolve_lifecycle(
                _LS.FAMILY_PLANS, None, condition=S.DISPOSITION_QUARANTINED
            )
            disp_styled = (
                term.format_lifecycle_marker(disp_resolved)
                + " "
                + term.style_lifecycle_text(disp_word, disp_resolved)
            )
        else:
            disp_styled = (
                term.status_256(disp_word)
                if getattr(term, "color", False)
                else disp_word
            )

        return f"- {lead}{status_padded} {type_prefix}{stem}{prio_txt}{blocking_txt}  {disp_styled}"

    try:
        if getattr(args, "all", False):

            def _refuse_all(msg: str) -> int:
                if ctx.is_agent or ctx.is_json:
                    res = CommandResult(
                        command="ipd lint",
                        status="cannot-run",
                        exit_code=2,
                        summary=msg,
                    )
                    return get_renderer(ctx).emit(res, ctx)
                print(f"error: {msg}")
                return 2

            raw_path = getattr(args, "path", None)
            roots: List[str]
            if isinstance(raw_path, str):
                roots = [raw_path]
            elif raw_path:
                roots = list(raw_path)
            else:
                roots = []

            if len(roots) > 1:
                return _refuse_all(
                    f"--all takes at most one repo root (got {len(roots)})."
                )

            root = Path(roots[0]) if roots else Path(".")
            if not root.is_dir():
                from agent_workflows.agent_schema import normalize_repo_path

                return _refuse_all(f"not a directory: {normalize_repo_path(root)}")

            base, files = _iter_plan_files(root)
            if base is None:
                from agent_workflows.agent_schema import normalize_repo_path

                return _refuse_all(
                    f"no plans tree located under {normalize_repo_path(root)}"
                )

            counts = {
                S.DISPOSITION_CONFORMING: 0,
                S.DISPOSITION_QUARANTINED: 0,
                S.DISPOSITION_LEGACY: 0,
                S.DISPOSITION_ERROR: 0,
            }
            all_diags: list[OutDiag] = []
            from agent_workflows import artifact_meta as _meta

            with _sel.scan_once(), _meta.scan_once(), _meta.ephemeral_if_uninitialized():
                membership_cache = None
                try:
                    from agent_workflows import (
                        orchestrator_readiness as _orch_readiness,
                    )

                    membership_cache = _orch_readiness.resolve_all_set_memberships(root)
                except Exception:
                    pass
                if checkpoint in ("author", "review-finalize"):
                    _prewarm_review_staleness(
                        [f for f in files if "pending" in f.parts]
                    )
                for f in files:
                    res = lint_file(
                        f,
                        checkpoint=checkpoint,
                        legacy=legacy,
                        citation_anchors=citation_anchors,
                        membership_cache=membership_cache,
                        require_peers=require_peers,
                    )
                    diags, disp = _with_name_check(res, f, legacy)
                    counts[disp] = counts.get(disp, 0) + 1
                    for d in diags:
                        all_diags.append(
                            OutDiag(
                                location=str(f),
                                rule=d.code,
                                detail=d.message,
                                severity="error"
                                if disp == S.DISPOSITION_ERROR
                                else "warning",
                            )
                        )
                    for a in getattr(res, "advisories", []):
                        all_diags.append(
                            OutDiag(
                                location=str(f),
                                rule=a.code,
                                detail=a.message,
                                severity="info",
                            )
                        )
                    if not (ctx.is_agent or ctx.is_json):
                        has_adv = bool(getattr(res, "advisories", []))
                        term.line(_format_lint_line(f, disp, has_advisories=has_adv))
                        if diags:
                            for d in diags:
                                loc_str = f"line {d.line}" if d.line else ""
                                rule_str = (
                                    f"{d.code} ({loc_str})" if loc_str else d.code
                                )
                                diag_txt = (
                                    term.color256(
                                        f"     ! {rule_str}: {d.message}", 196
                                    )
                                    if getattr(term, "color", False)
                                    else f"     ! {rule_str}: {d.message}"
                                )
                                term.line(diag_txt)
                        if has_adv:
                            for a in _visible_advisories(res.advisories, detail):
                                loc_str = f"line {a.line}" if a.line else ""
                                rule_str = (
                                    f"{a.code} ({loc_str})" if loc_str else a.code
                                )
                                adv_txt = (
                                    term.color256(
                                        f"     ? advisory: {rule_str}: {a.message}", 214
                                    )
                                    if getattr(term, "color", False)
                                    else f"     ? advisory: {rule_str}: {a.message}"
                                )
                                term.line(adv_txt)

            any_error = bool(counts.get(S.DISPOSITION_ERROR, 0))
            exit_code = 1 if any_error else 0
            if ctx.is_agent or ctx.is_json:
                status = "clean" if not any_error else "findings"
                res = CommandResult(
                    command="ipd lint",
                    status=status,
                    exit_code=exit_code,
                    summary=f"linted {len(files)} plan(s)",
                    diagnostics=all_diags,
                    evidence=[
                        Evidence(key="plans-inventory", value=counts, status=status)
                    ],
                    data={"counts": counts, "files": [str(f) for f in files]},
                )
                return get_renderer(ctx).emit(res, ctx)

            term.line("counts: " + ", ".join(f"{k}={v}" for k, v in counts.items()))
            return exit_code

        # awlintmulti Order 01: `path` is now a LIST (nargs="*"). Lint the explicit files when given,
        # else default to every pending plan across both pending dirs.
        target = getattr(args, "path", None)
        paths: List[Path]
        if isinstance(target, str):
            paths = [Path(target)]  # back-compat: a single string
        elif target:
            paths = [Path(p) for p in target]
        else:
            paths = _default_pending_files()
        if not paths:
            err_msg = "no IPD files to lint (none given and no pending plans found)."
            if ctx.is_agent or ctx.is_json:
                res = CommandResult(
                    command="ipd lint",
                    status="cannot-run",
                    exit_code=2,
                    summary=err_msg,
                )
                return get_renderer(ctx).emit(res, ctx)
            print(f"error: {err_msg}")
            return 2

        any_error = False
        all_diags = []
        membership_cache = None
        from agent_workflows import artifact_meta as _meta

        with _sel.scan_once(), _meta.scan_once(), _meta.ephemeral_if_uninitialized():
            if paths:
                try:
                    from agent_workflows import (
                        orchestrator_readiness as _orch_readiness,
                    )

                    repo_root = _plan_repo_root(paths[0])
                    membership_cache = _orch_readiness.resolve_all_set_memberships(
                        repo_root
                    )
                except Exception:
                    pass
                if checkpoint in ("author", "review-finalize") and len(paths) > 1:
                    _prewarm_review_staleness(paths)
            for path in paths:
                if not path.is_file():
                    err_msg = f"not a file: {path}"
                    if ctx.is_agent or ctx.is_json:
                        res = CommandResult(
                            command="ipd lint",
                            status="cannot-run",
                            exit_code=2,
                            summary=err_msg,
                        )
                        return get_renderer(ctx).emit(res, ctx)
                    print(f"error: {err_msg}")
                    return 2
                res = lint_file(
                    path,
                    checkpoint=checkpoint,
                    legacy=legacy,
                    citation_anchors=citation_anchors,
                    membership_cache=membership_cache,
                    require_peers=require_peers,
                )
                diags, disp = _with_name_check(res, path, legacy)
                if disp == S.DISPOSITION_ERROR:
                    any_error = True
                for d in diags:
                    all_diags.append(
                        OutDiag(
                            location=str(path),
                            rule=d.code,
                            detail=d.message,
                            severity="error"
                            if disp == S.DISPOSITION_ERROR
                            else "warning",
                        )
                    )
                for a in getattr(res, "advisories", []):
                    all_diags.append(
                        OutDiag(
                            location=str(path),
                            rule=a.code,
                            detail=a.message,
                            severity="info",
                        )
                    )
                if not (ctx.is_agent or ctx.is_json):
                    has_adv = bool(getattr(res, "advisories", []))
                    term.line(_format_lint_line(path, disp, has_advisories=has_adv))
                    if diags:
                        for d in diags:
                            loc_str = f"line {d.line}" if d.line else ""
                            rule_str = f"{d.code} ({loc_str})" if loc_str else d.code
                            diag_txt = (
                                term.color256(f"     ! {rule_str}: {d.message}", 196)
                                if getattr(term, "color", False)
                                else f"     ! {rule_str}: {d.message}"
                            )
                            term.line(diag_txt)
                    if has_adv:
                        for a in _visible_advisories(res.advisories, detail):
                            loc_str = f"line {a.line}" if a.line else ""
                            rule_str = f"{a.code} ({loc_str})" if loc_str else a.code
                            adv_txt = (
                                term.color256(
                                    f"     ? advisory: {rule_str}: {a.message}", 214
                                )
                                if getattr(term, "color", False)
                                else f"     ? advisory: {rule_str}: {a.message}"
                            )
                            term.line(adv_txt)

        exit_code = 1 if any_error else 0
        if ctx.is_agent or ctx.is_json:
            status = "clean" if not any_error else "findings"
            summary = (
                f"linted {len(paths)} plan(s)"
                if not any_error
                else f"lint detected violation(s) in {len(paths)} plan(s)"
            )
            res = CommandResult(
                command="ipd lint",
                status=status,
                exit_code=exit_code,
                summary=summary,
                diagnostics=all_diags,
                evidence=[
                    Evidence(
                        key="plans-lint",
                        value={"files": len(paths), "errors": any_error},
                        status=status,
                    )
                ],
                data={"files": [str(p) for p in paths]},
            )
            return get_renderer(ctx).emit(res, ctx)

        return exit_code
    except (
        Exception
    ) as exc:  # invocation/internal failure -> exit 2, never a false pass
        if ctx.is_agent or ctx.is_json:
            res = CommandResult(
                command="ipd lint",
                status="cannot-run",
                exit_code=2,
                summary=f"lint failed to run: {exc}",
            )
            return get_renderer(ctx).emit(res, ctx)
        print(f"error: lint failed to run: {exc}")
        return 2
